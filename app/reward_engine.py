"""Multi-Dimensional Reward Engine (MDRE).
Tính toán hàm điểm thưởng Học Tăng Cường (Reinforcement Learning - RL Reward)
đa chiều chuẩn mực cho AI Agents trong kiến trúc phần mềm doanh nghiệp, tương thích với Microsoft Agent Lightning & verl.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class RewardBreakdown:
    unit_test_score: float = 0.0          # [0.0, 1.0]
    sast_security_score: float = 0.0      # [-1.0, 1.0] (Trừ điểm nặng nếu rò rỉ secret / injection)
    subsystem_isolation_score: float = 0.0 # [-1.0, 1.0] (Trừ điểm nếu coupling xuyên phân hệ)
    contract_conformance_score: float = 0.0 # [-1.0, 1.0] (Trừ điểm nếu breaking contract)
    efficiency_score: float = 0.0         # [0.0, 1.0]

    total_reward: float = 0.0             # [-1.0, 1.0]
    verdict: str = "SUBOPTIMAL"           # OPTIMAL, ACCEPTABLE, SUBOPTIMAL, REJECTED
    penalties: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_reward": round(self.total_reward, 4),
            "verdict": self.verdict,
            "components": {
                "unit_test": {"score": round(self.unit_test_score, 4), "weight": 0.35},
                "sast_security": {"score": round(self.sast_security_score, 4), "weight": 0.25},
                "subsystem_isolation": {"score": round(self.subsystem_isolation_score, 4), "weight": 0.15},
                "contract_conformance": {"score": round(self.contract_conformance_score, 4), "weight": 0.15},
                "efficiency": {"score": round(self.efficiency_score, 4), "weight": 0.10},
            },
            "penalties": self.penalties,
            "details": self.details,
            "timestamp": datetime.now().isoformat(),
        }


class AgenticRewardEngine:
    """Bộ tính điểm thưởng RL cho Agentic Coding và Self-Improving SDLC."""

    WEIGHT_UNIT = 0.35
    WEIGHT_SAST = 0.25
    WEIGHT_ISOLATION = 0.15
    WEIGHT_CONTRACT = 0.15
    WEIGHT_EFFICIENCY = 0.10

    def calculate_reward(
        self,
        qa_result: Optional[Dict[str, Any]] = None,
        sast_result: Optional[Dict[str, Any]] = None,
        isolation_result: Optional[Dict[str, Any]] = None,
        contract_result: Optional[Dict[str, Any]] = None,
        execution_metrics: Optional[Dict[str, Any]] = None,
    ) -> RewardBreakdown:
        qa = qa_result or {}
        sast = sast_result or {}
        iso = isolation_result or {}
        ctr = contract_result or {}
        eff = execution_metrics or {}

        penalties: List[str] = []

        # 1. Unit Test Score [0.0 -> 1.0]
        # Nếu test pass 100%: 1.0. Nếu thất bại hoàn toàn: 0.0
        unit_passed = qa.get("status") == "PASSED" or qa.get("passed", False)
        tests_run = int(qa.get("tests_run") or 0)
        failures = len(qa.get("failures") or [])
        errors = len(qa.get("errors") or [])
        total_failed = failures + errors

        if tests_run > 0 and total_failed == 0 and unit_passed:
            r_unit = 1.0
        elif tests_run > 0:
            pass_rate = max(0.0, (tests_run - total_failed) / tests_run)
            r_unit = pass_rate * 0.7  # Phạt nếu có test fail
            penalties.append(f"Unit Tests thất bại {total_failed}/{tests_run} cases")
        else:
            r_unit = 0.5 if unit_passed else 0.0

        # 2. SAST Security Score [-1.0 -> 1.0]
        # Phát hiện CWE critical / secrets rò rỉ -> Trừ điểm nặng (-1.0)
        sast_passed = sast.get("passed", True)
        sast_findings = sast.get("findings") or []
        critical_cwe = [f for f in sast_findings if "cwe" in str(f).lower() or "secret" in str(f).lower() or "eval" in str(f).lower() or "exec" in str(f).lower()]

        if not sast_passed or critical_cwe:
            r_sast = -1.0
            penalties.append(f"Vi phạm bảo mật SAST nghiêm trọng ({len(critical_cwe)} CWE/secrets)")
        elif sast_findings:
            r_sast = 0.2
            penalties.append(f"Cảnh báo bảo mật code ({len(sast_findings)} findings)")
        else:
            r_sast = 1.0

        # 3. Subsystem Isolation Score [-1.0 -> 1.0]
        # Phân rã Bounded Context: Cấm direct cross-subsystem import
        iso_passed = iso.get("passed", True)
        iso_findings = iso.get("findings") or []
        if not iso_passed or iso_findings:
            r_iso = -1.0
            penalties.append(f"Vi phạm ranh giới Bounded Context ({len(iso_findings)} direct cross-imports)")
        else:
            r_iso = 1.0

        # 4. Contract Conformance Score [-1.0 -> 1.0]
        # Tuân thủ Interface Contracts (OpenAPI & Event Schemas)
        ctr_passed = ctr.get("passed", True)
        has_breaking = ctr.get("has_breaking_changes", False) or ctr.get("is_breaking", False)
        ctr_findings = ctr.get("findings") or []

        if has_breaking:
            r_ctr = -1.0
            penalties.append("Phát hiện thay đổi phá vỡ tương thích Interface Contract (Breaking Change)")
        elif not ctr_passed or ctr_findings:
            r_ctr = 0.0
            penalties.append(f"Không tuân thủ đầy đủ hợp đồng ({len(ctr_findings)} vi phạm schema)")
        else:
            r_ctr = 1.0

        # 5. Efficiency Score [0.0 -> 1.0]
        # Thời gian thực thi và chi phí token hợp lý
        duration_s = float(eff.get("duration_seconds") or 0.0)
        token_count = int(eff.get("total_tokens") or 0)
        loc = int(eff.get("loc") or 50)

        # Chuẩn hóa hiệu năng
        if duration_s > 180.0:
            r_eff = 0.3
            penalties.append(f"Thời gian thực thi kéo dài ({duration_s:.1f}s > 180s)")
        elif token_count > 8000:
            r_eff = 0.5
            penalties.append(f"Kích thước token vượt ngưỡng ({token_count} tokens > 8.000)")
        else:
            r_eff = 1.0

        # Tổng hợp điểm có trọng số
        total = (
            (self.WEIGHT_UNIT * r_unit) +
            (self.WEIGHT_SAST * max(-1.0, r_sast)) +
            (self.WEIGHT_ISOLATION * max(-1.0, r_iso)) +
            (self.WEIGHT_CONTRACT * max(-1.0, r_ctr)) +
            (self.WEIGHT_EFFICIENCY * r_eff)
        )
        total = max(-1.0, min(1.0, total))

        if total >= 0.85:
            verdict = "OPTIMAL"
        elif total >= 0.5:
            verdict = "ACCEPTABLE"
        elif total >= 0.0:
            verdict = "SUBOPTIMAL"
        else:
            verdict = "REJECTED"

        return RewardBreakdown(
            unit_test_score=r_unit,
            sast_security_score=r_sast,
            subsystem_isolation_score=r_iso,
            contract_conformance_score=r_ctr,
            efficiency_score=r_eff,
            total_reward=total,
            verdict=verdict,
            penalties=penalties,
            details={
                "tests_run": tests_run,
                "tests_failed": total_failed,
                "sast_issues": len(sast_findings),
                "isolation_issues": len(iso_findings),
                "duration_seconds": duration_s,
            }
        )


reward_engine = AgenticRewardEngine()

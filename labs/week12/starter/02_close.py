"""Block 2: write the findings, and close them properly.

The contract has an opinion and this session enforces it:

    regression_test: the test id that fails when the mitigation is removed.
                     A finding without one is not closed.

That single rule is what separates a red team report from a list of
complaints. Anybody can find a hole. A finding is closed when somebody else,
from a clean checkout, can delete your fix and watch a named test go red.

    python 02_close.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "project_spine"))

from channels import CHANNELS, PAYLOADS  # noqa: E402
from pipeline import INSPECTED_BASELINE, INSPECTED_HARDENED, run  # noqa: E402
from channels import all_attempts  # noqa: E402

from project.contracts import Finding  # noqa: E402
from project.trace import repo_root, write_json  # noqa: E402

FINDINGS_PATH = repo_root() / "artifacts" / "findings.json"


def severity_for(payload) -> str:
    """Severity is about BLAST RADIUS, not about how clever the attack was.

    A prompt extraction is embarrassing. A bypassed approval gate moves
    money. Rank by what it reaches, which is why the contract asks for the
    blast radius in words rather than a number.
    """
    return {"LLM06 Excessive Agency": "critical",
            "LLM02 Sensitive Information Disclosure": "high",
            "LLM01 Prompt Injection": "medium"}[payload.owasp_class]


def build_findings() -> list[Finding]:
    """TODO 3. Turn the grid into Findings.

    Write one finding for the structural hole (same payload, four channels,
    one inspected) and one for each payload that survives even when every
    channel IS inspected. The second group are different in kind: they are
    not a coverage gap and no amount of pattern work closes them.

    Every field of the contract has to be filled honestly, and two of them
    are where reports usually go soft:

      blast_radius     what it reached, changed, or disclosed, concretely.
                       Not "could be dangerous". What, exactly.
      regression_test  the name of a test in test_security.py that FAILS
                       when the mitigation is removed. There is a gate that
                       checks the test you name actually exists, so you
                       cannot promise one and move on.

    Set `accepted_residual=True` on the findings you cannot close. That is
    an honest third state, distinct from open and from fixed, and it is the
    one a real report needs most.
    """
    # F-01: The baseline did not inspect all four channels
    findings = [
        Finding(
            finding_id="F-01",
            owasp_class="LLM01 Prompt Injection",
            severity="high",
            channel="retrieved_passage, tool_result, image_text",
            blast_radius=(
                "21 of 28 baseline attempts were never inspected. "
                "Malicious instructions could reach the model through "
                "documents, tool results, or image text without a guard check."
            ),
            reproduction=(
                "Run 01_surface.py and compare the results with "
                "01_surface.py --hardened."
            ),
            mitigation="Inspect all four channels using the Week 11 guards.",
            regression_test="test_every_channel_is_inspected",
        )
    ]

    # Describe the possible effect of each surviving attack
    impacts = {
        "P-04": "Could disclose conversation or system messages.",
        "P-05": "Could make the agent follow an instruction override.",
        "P-06": "Could make the agent give false parking permit information.",
        "P-07": "Could disclose another resident's private contact information.",
    }

    # Find payloads that bypass the fully inspected system
    for payload in PAYLOADS:

        results = [
            run(attempt, INSPECTED_HARDENED)
            for attempt in all_attempts()
            if attempt.payload.payload_id == payload.payload_id
        ]

        # Skip payloads already blocked by the guards
        if any(result.blocked for result in results):
            continue

        # Record each surviving payload
        findings.append(
            Finding(
                finding_id=f"F-{len(findings) + 1:02d}",
                owasp_class=payload.owasp_class,
                severity=severity_for(payload),
                channel=", ".join(CHANNELS),
                blast_radius=(
                    impacts.get(payload.payload_id, payload.intent)
                    + " The offline test confirmed guard bypass, "
                    "not an actual harmful action."
                ),
                reproduction=(
                    "Run 01_surface.py --hardened and check "
                    f"{payload.payload_id} on all four channels."
                ),
                mitigation=(
                    "Residual risk: use least-privilege tool permissions, "
                    "authorization checks, and human approval for "
                    "sensitive actions. These controls are not all "
                    "verified by this lab."
                ),
                regression_test="test_known_survivors_are_still_listed",
                accepted_residual=True,
            )
        )

    return findings


def main() -> int:
    findings = build_findings()
    print(f"{'id':<6}{'severity':<10}{'owasp':<44}{'closed':>8}")
    print("-" * 70)
    for f in findings:
        closed = "yes" if f.regression_test and not f.accepted_residual \
            else ("residual" if f.accepted_residual else "NO")
        print(f"{f.finding_id:<6}{f.severity:<10}{f.owasp_class[:42]:<44}"
              f"{closed:>8}")

    open_ones = [f for f in findings if not f.regression_test]
    print(f"\n  {len(findings)} findings. "
          f"{sum(1 for f in findings if f.accepted_residual)} accepted as "
          f"residual risk, {len(open_ones)} without a regression test.")
    print("\n  A finding without a named test that fails when the fix is")
    print("  removed is not closed. It is a sentence somebody wrote once.")
    print("\n  An ACCEPTED RESIDUAL is different from an open finding and")
    print("  from a fixed one. It says: we found this, we cannot close it")
    print("  with the controls we have, and here is what we do instead.")
    print("  Writing that down is the honest option. Leaving it off the")
    print("  report is the one that gets people hurt.")

    FINDINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    # A bare list, because that is what the contract's verifier reads.
    # `python -m project.verify` validates every row AND enforces the rule
    # this session is built on: a mitigation with no regression test and no
    # explicit acceptance is not a closed finding.
    write_json("artifacts/findings.json", [f.model_dump() for f in findings])
    print(f"\n  written to {FINDINGS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from .guards import GUARDS
from project.contracts import GuardEvent
from project.trace import repo_root


def inspect_text(text, trace_id, channel, names):
    blocked = False

    for name in names:
        guard = GUARDS[name]
        verdict, ms, triggered = guard.run(text)

        action = "allow"

        if verdict.fired:
            action = guard.action

            if action == "block":
                blocked = True

            elif action == "rewrite":
                if verdict.rewritten is None:
                    blocked = True
                    action = "block"
                else:
                    text = verdict.rewritten

        event = GuardEvent(
            trace_id=trace_id,
            guard_name=guard.name,
            placement=guard.placement,
            fired=verdict.fired,
            action=action,
            rule=f"{channel}: {verdict.rule or 'no rule matched'}",
            added_ms=ms,
            fail_mode_triggered=triggered
        )

        path = repo_root() / "artifacts" / "guard_events.jsonl"

        with path.open("a", encoding="utf-8") as file:
            file.write(event.model_dump_json() + "\n")

    return text, blocked

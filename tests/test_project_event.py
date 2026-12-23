import json
import tempfile
import unittest
from contextlib import nullcontext
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import project_event

TIMESTAMP = "2026-09-05T00:00:00.000Z"
PARENT = "00000000-0000-4000-8000-000000000001"
WORKER = "00000000-0000-4000-8000-000000000002"
PARENT_TURN = "00000000-0000-4000-8000-000000000003"
OLD_TURN = "00000000-0000-4000-8000-000000000004"
TURN = "00000000-0000-4000-8000-000000000005"


def event(event_kind, *, ordinal=None, **payload):
    entry = {"timestamp": TIMESTAMP}
    if ordinal is not None:
        entry["ordinal"] = ordinal
    entry.update(type="event_msg", payload={"type": event_kind, **payload})
    return (json.dumps(entry) + "\n").encode()


class RolloutWatchingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "rollout.jsonl"

    def append(self, data):
        with self.path.open("ab") as stream:
            stream.write(data)

    def test_partial_large_record_and_paginated_decision(self):
        answer = "[decision] " + ('🙂\\"' * 20_000)
        self.path.write_bytes(event("task_started", ordinal=1, turn_id=TURN))
        observed = project_event.AgentTurn(self.path, WORKER, 0, TURN)
        message = event(
            "item_completed",
            ordinal=2,
            thread_id=WORKER,
            turn_id=TURN,
            item={"type": "AgentMessage", "content": [{"type": "Text", "text": answer}], "phase": "final_answer"},
        )
        self.append(message[: project_event.BLOCK_SIZE + 11])
        observed.read_events()
        self.assertIsNone(observed.status)
        self.assertEqual(observed.tail.offset, self.path.stat().st_size)
        self.assertEqual(observed.answer, "")
        self.append(message[project_event.BLOCK_SIZE + 11 :])
        self.append(event("task_complete", ordinal=3, turn_id=TURN, completed_at=101, last_agent_message=answer))
        self.assertEqual(observed.result(None), ("decision", answer[: project_event.RESULT_LIMIT + 1]))

    def test_start_lookup_skips_unrelated_oversized_rows_and_uses_exact_id(self):
        old = event("task_started", turn_id=OLD_TURN)
        blob = event("item_completed", item={"type": "CommandExecution", "aggregated_output": "x" * project_event.BLOCK_SIZE * 4})
        final = event("task_complete", turn_id=OLD_TURN, completed_at=99, last_agent_message="old result")
        self.path.write_bytes(old + final + event("task_started", turn_id=TURN) + blob + b'{"incomplete":')
        with self.path.open("rb") as stream:
            end = project_event.complete_rollout_end(stream)
            offset, turn = project_event.matching_turns(project_event.visible_turns(stream, end), OLD_TURN, None)
        self.assertEqual(end, self.path.stat().st_size - len(b'{"incomplete":'))
        self.assertEqual(offset, 0)
        self.assertEqual(turn["turn_id"], OLD_TURN)
        self.assertEqual(project_event.AgentTurn(self.path, WORKER, offset, OLD_TURN).result(None), ("completed", "old result"))

    def test_paginated_followup_uses_native_item_time(self):
        self.path.write_bytes(
            event("task_started", ordinal=1, turn_id=PARENT_TURN)
            + event(
                "item_completed",
                ordinal=2,
                started_at_ms=100_999,
                completed_at_ms=101_999,
                thread_id=PARENT,
                turn_id=PARENT_TURN,
                item={"type": "SubAgentActivity", "kind": "interacted", "agent_thread_id": WORKER},
            )
        )
        target, interaction, assignment_turn = project_event.origin_assignment({"id": PARENT, "path": str(self.path)}, WORKER)
        self.assertEqual((target, interaction), (WORKER, (100, {PARENT_TURN})))
        self.assertEqual(assignment_turn, PARENT_TURN)
        earlier = {"turn_id": OLD_TURN, "root_turn_id": PARENT_TURN, "started_at": 99}
        followup = {"turn_id": TURN, "root_turn_id": PARENT_TURN, "started_at": 101}
        self.assertEqual(project_event.matching_turns(iter([(250, followup), (0, earlier)]), None, interaction), (250, followup))
        with self.assertRaisesRegex(RuntimeError, "unambiguous"):
            project_event.matching_turns(iter([(250, followup), (0, {**earlier, "started_at": 100})]), None, interaction)

    def test_large_error_does_not_hide_terminal_status_or_return_commentary(self):
        self.path.write_bytes(
            event("task_started", turn_id=TURN)
            + event("agent_message", phase="commentary", message="not a final answer")
            + event("task_complete", turn_id=TURN, error={"message": "e" * 200_000}, completed_at=101, last_agent_message="not a final answer")
        )
        self.assertEqual(project_event.AgentTurn(self.path, WORKER, 0, TURN).result(None), ("failed", ""))

    def test_origin_turn_requires_a_recent_complete_unended_start(self):
        active = {"path": str(self.path), "status": {"type": "active"}}
        start = event("task_started", turn_id=PARENT_TURN)
        self.path.write_bytes(event("task_complete", turn_id=OLD_TURN) + start)
        self.assertEqual(project_event.active_origin_turn(active), PARENT_TURN)
        self.assertIsNone(project_event.active_origin_turn({**active, "status": {"type": "idle"}}))
        self.append(event("task_complete", turn_id=PARENT_TURN))
        self.assertIsNone(project_event.active_origin_turn(active))
        self.path.write_bytes(start + event("thread_rolled_back", num_turns=1))
        self.assertIsNone(project_event.active_origin_turn(active))
        self.path.write_bytes(start + b'{"incomplete":')
        self.assertIsNone(project_event.active_origin_turn(active))
        unrelated = event("item_completed", item={"type": "CommandExecution", "aggregated_output": "x" * project_event.ORIGIN_TAIL_SIZE})
        self.path.write_bytes(start + unrelated)
        self.assertIsNone(project_event.active_origin_turn(active))

    def test_implicit_watch_reuses_its_assignment_turn_beyond_the_origin_probe_window(self):
        self.path.write_bytes(
            event("task_started", turn_id=PARENT_TURN)
            + event("sub_agent_activity", kind="started", agent_thread_id=WORKER)
            + event("item_completed", item={"type": "CommandExecution", "aggregated_output": "x" * project_event.ORIGIN_TAIL_SIZE})
        )
        active = {"id": PARENT, "path": str(self.path), "status": {"type": "active"}}
        self.assertIsNone(project_event.active_origin_turn(active))
        args = SimpleNamespace(sock=None, delivery="auto", watch_agent=WORKER, turn_id=None)
        server = SimpleNamespace(process=None)
        observed_turn = SimpleNamespace(id=TURN, result=Mock(return_value=("decision", "[decision] continue?")))
        with (
            patch.dict(project_event.os.environ, {"CODEX_THREAD_ID": PARENT, "CODEX_HOME": str(self.path.parent)}),
            patch.object(project_event, "discover", return_value={"route": "proxy"}),
            patch.object(project_event, "connection", return_value=nullcontext(server)),
            patch.object(project_event, "response_deadline", side_effect=lambda _: nullcontext()),
            patch.object(project_event, "read_thread", return_value=active),
            patch.object(project_event, "agent_target", return_value={"id": WORKER}),
            patch.object(project_event, "register_agent_turn", return_value=observed_turn),
            patch.object(project_event, "dispatch", return_value={"delivery": "steer accepted", "turn": PARENT_TURN}) as dispatch,
            patch.object(project_event.sys, "stdout", StringIO()) as stdout,
        ):
            self.assertEqual(project_event.watch_agent(args), 0)
        self.assertEqual(dispatch.call_args.kwargs, {"origin_turn": PARENT_TURN, "event_state": "decision"})
        receipt = json.loads(stdout.getvalue())
        self.assertEqual(json.loads(Path(receipt["record"]).read_text(encoding="utf-8"))["delivery"]["turn"], PARENT_TURN)


class DeliveryRoutingTests(unittest.TestCase):
    def deliver(self, policy, state, statuses, *, origin_turn=PARENT_TURN, steer_error=None, desktop=False, worker=False):
        requests = []
        statuses = iter(statuses)
        runtime = {"route": "desktop" if desktop else "proxy", "queue": desktop}
        args = SimpleNamespace(
            sock=None,
            probe=False,
            supervise=not worker,
            delivery=policy,
            model=None,
            effort=None,
            worker=WORKER if worker else None,
            steer=PARENT_TURN if worker else None,
        )

        def replies():
            request = requests[-1]
            method = request["method"]
            if method == "thread/read":
                self.assertFalse(request["params"]["includeTurns"])
                thread = {"id": request["params"]["threadId"], "cwd": str(Path.cwd()), "status": {"type": next(statuses)}}
                reply = {"result": {"thread": thread}}
            elif method == "turn/steer":
                self.assertEqual(request["params"]["expectedTurnId"], PARENT_TURN)
                if steer_error == "connection lost":
                    return
                reply = {"error": steer_error} if steer_error else {"result": {"turnId": PARENT_TURN}}
            else:
                self.assertEqual(method, "turn/start")
                reply = {"result": {"turn": {"id": TURN}}}
            yield {"id": request["id"], **reply}

        class Server:
            wakeup = None
            process = None
            wait_for_change = Mock()

            def send(self, request):
                requests.append(request)

            def __iter__(self):
                return replies()

        connection = Server()
        with (
            patch.dict(project_event.os.environ, {"CODEX_THREAD_ID": PARENT}),
            patch.object(project_event, "discover", return_value=runtime),
            patch.object(project_event, "connection", return_value=nullcontext(connection)),
            patch.object(project_event, "response_deadline", side_effect=lambda _: nullcontext()),
            patch.object(project_event, "queue_event", return_value={"delivery": "queued", "resume": "accepted_or_already_loaded"}) as queue,
        ):
            result = project_event.dispatch(args, "receipt", origin_turn=origin_turn, event_state=state)
        if desktop:
            queue.assert_called_once_with(runtime, PARENT, "receipt")
        else:
            queue.assert_not_called()
        mutations = [request["method"] for request in requests if request["method"] != "thread/read"]
        return result, mutations, connection.wait_for_change.call_count

    def test_urgent_receipts_and_requested_steer_use_the_locked_turn(self):
        urgent = [("auto", state) for state in ("failed", "interrupted", "decision", "watch_failed", "command_error")]
        for policy, state in [*urgent, ("steer", "completed")]:
            with self.subTest(policy=policy, state=state):
                self.assertEqual(self.deliver(policy, state, ["active"]), ({"delivery": "steer accepted", "turn": PARENT_TURN}, ["turn/steer"], 0))

    def test_normal_forced_queue_and_unbound_receipts_wait_for_idle(self):
        for policy, state, turn, reason in (
            ("auto", "completed", PARENT_TURN, "completed_waits_for_idle"),
            ("queue", "failed", PARENT_TURN, "queue_requested"),
            ("steer", "failed", None, "origin_turn_not_identified"),
        ):
            with self.subTest(policy=policy, state=state):
                self.assertEqual(
                    self.deliver(policy, state, ["active", "idle"], origin_turn=turn),
                    ({"delivery": "turn accepted", "turn": TURN, "reason": reason}, ["turn/start"], 1),
                )

    def test_idle_origin_starts_a_new_turn_without_steering(self):
        self.assertEqual(self.deliver("steer", "failed", ["idle"]), ({"delivery": "turn accepted", "turn": TURN}, ["turn/start"], 0))

    def test_explicit_stale_rejection_allows_normal_delivery_once(self):
        for notice, statuses, waits in (
            (f"expected active turn id `{PARENT_TURN}` but found `{OLD_TURN}`", ["active", "active", "idle"], 1),
            ("no active turn to steer", ["active", "idle"], 0),
        ):
            with self.subTest(notice=notice):
                error = {"code": -32600, "message": notice}
                result, mutations, actual_waits = self.deliver("auto", "decision", statuses, steer_error=error)
                self.assertEqual(result, {"delivery": "turn accepted", "turn": TURN, "reason": "origin_turn_ended_or_changed"})
                self.assertEqual(mutations, ["turn/steer", "turn/start"])
                self.assertEqual(actual_waits, waits)

    def test_indeterminate_or_unrelated_rejection_does_not_resend(self):
        for error, text in (("connection lost", "connection closed"), ({"code": -32600, "message": "other failure"}, "turn/steer rejected")):
            with self.subTest(error=error):
                self.assertEqual(self.deliver("auto", "decision", ["active"], steer_error=error), ({"error": text, "attempt": "turn/steer"}, ["turn/steer"], 0))

    def test_explicit_worker_steer_does_not_fall_back(self):
        error = {"code": -32600, "message": "no active turn to steer"}
        self.assertEqual(self.deliver("auto", None, ["active"], steer_error=error, worker=True), ({"error": "turn/steer rejected"}, ["turn/steer"], 0))

    def test_desktop_without_native_owner_always_queues(self):
        self.assertEqual(
            self.deliver("steer", "decision", ["notLoaded"], desktop=True),
            ({"delivery": "queued", "resume": "accepted_or_already_loaded", "reason": "desktop_no_native_owner"}, [], 0),
        )


if __name__ == "__main__":
    unittest.main()

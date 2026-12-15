"""A deliberate Stop is not a rejected request; side effects still need care."""
import pytest
from agent.turn_failure_copy import (
    failed_turn_notice, untyped_failed_turn_display_kind, FAILED_TURN_DISPLAY_KIND,
    FAILED_TURN_NOTICE, PARTIAL_FAILED_TURN_NOTICE, STOPPED_TURN_NOTICE, PARTIAL_STOPPED_TURN_NOTICE,
)

@pytest.mark.parametrize('messages', [[], [{'role': 'assistant', 'content': 'partial'}]])
def test_stopped_generation_is_not_reported_as_unprocessed(messages):
    assert failed_turn_notice(messages, interrupted=True) == STOPPED_TURN_NOTICE
    assert failed_turn_notice(messages) == FAILED_TURN_NOTICE

@pytest.mark.parametrize('messages', [
    [{'role': 'tool', 'content': 'saved'}],
    [{'role': 'assistant', 'tool_calls': [{'id': 't1'}]}],
])
def test_stop_preserves_side_effect_warning(messages):
    assert failed_turn_notice(messages, interrupted=True) == PARTIAL_STOPPED_TURN_NOTICE
    assert failed_turn_notice(messages) == PARTIAL_FAILED_TURN_NOTICE

def test_stopped_notice_is_display_only():
    assert untyped_failed_turn_display_kind('assistant', STOPPED_TURN_NOTICE) == FAILED_TURN_DISPLAY_KIND
    assert untyped_failed_turn_display_kind('assistant', PARTIAL_STOPPED_TURN_NOTICE) == FAILED_TURN_DISPLAY_KIND
    assert untyped_failed_turn_display_kind('user', STOPPED_TURN_NOTICE) is None

def test_gateway_uses_same_stop_contract():
    from gateway.run_turn import GatewayTurnMixin
    result={'interrupted':True,'messages':[{'role':'user','content':'test'}],'history_offset':0}
    assert GatewayTurnMixin._hmwa_failed_turn_notice(None,result) == STOPPED_TURN_NOTICE
    result['messages'].append({'role':'tool','content':'saved'})
    assert GatewayTurnMixin._hmwa_failed_turn_notice(None,result) == PARTIAL_STOPPED_TURN_NOTICE


def test_uncertain_managed_request_keeps_a_safe_reference_in_failed_turn_notice():
    from gateway.run_turn import GatewayTurnMixin

    request_id = 'e4bf0e40-9df3-4616-82d1-3bcbe39f172d'
    result = {
        'failure_reason': 'managed_request_outcome_unknown',
        'managed_request_id': request_id,
        'messages': [{'role': 'user', 'content': 'Prepare an invoice summary'}],
        'history_offset': 0,
    }
    notice = failed_turn_notice(result['messages'], managed_request_id=request_id)
    assert request_id in notice
    assert 'may have been accepted' in notice
    assert 'not processed' not in notice
    assert GatewayTurnMixin._hmwa_failed_turn_notice(None, result) == notice
    assert request_id not in failed_turn_notice(result['messages'], managed_request_id='untrusted text')


def test_uncertain_managed_request_preserves_prior_tool_effect_warning():
    from gateway.run_turn import GatewayTurnMixin

    request_id = 'e4bf0e40-9df3-4616-82d1-3bcbe39f172d'
    messages = [
        {'role': 'user', 'content': 'Check the invoice'},
        {'role': 'assistant', 'tool_calls': [{'id': 'lookup-1'}]},
        {'role': 'tool', 'content': 'Invoice found', 'tool_call_id': 'lookup-1'},
    ]
    result = {
        'failure_reason': 'managed_request_outcome_unknown',
        'managed_request_id': request_id,
        'messages': messages,
        'history_offset': 0,
    }
    notice = failed_turn_notice(messages, managed_request_id=request_id)
    assert request_id in notice
    assert 'Some actions may already have run' in notice
    assert 'verify their effects' in notice
    assert 'does not make a retry safe' in notice
    assert GatewayTurnMixin._hmwa_failed_turn_notice(None, result) == notice

    response = f'The request outcome is uncertain. Request reference: {request_id}.'
    displayed = GatewayTurnMixin._hmwa_add_failed_turn_notice(None, response, notice)
    assert displayed.count(request_id) == 1
    assert 'Some actions may already have run' in displayed


def test_uncertain_managed_request_tool_tail_is_durable_once(tmp_path):
    from agent.conversation_loop import _close_durable_failed_turn
    from hermes_state import SessionDB

    request_id = 'e4bf0e40-9df3-4616-82d1-3bcbe39f172d'
    db_path = tmp_path / 'state.db'
    db = SessionDB(db_path)
    db.create_session('uncertain-tool-turn', 'cli', model='synapsek-auto')
    messages = [
        {'role': 'user', 'content': 'Check the invoice'},
        {'role': 'assistant', 'tool_calls': [{
            'id': 'lookup-1', 'type': 'function',
            'function': {'name': 'lookup_invoice', 'arguments': '{}'},
        }]},
        {'role': 'tool', 'content': 'Invoice found', 'tool_call_id': 'lookup-1'},
    ]
    for message in messages:
        db.append_message('uncertain-tool-turn', **message)

    class Agent:
        _session_db = db
        _persist_disabled = False
        session_id = 'uncertain-tool-turn'

        def _flush_messages_to_session_db(self, current):
            db.append_message(self.session_id, **current[-1])

    result = {
        'completed': False,
        'failure_reason': 'managed_request_outcome_unknown',
        'managed_request_id': request_id,
        'current_turn_user_idx': 0,
        'messages': messages,
    }
    try:
        _close_durable_failed_turn(Agent(), result)
        _close_durable_failed_turn(Agent(), result)
    finally:
        db.close()

    reopened = SessionDB(db_path, read_only=True)
    try:
        saved = reopened.get_messages('uncertain-tool-turn')
        assert [row['role'] for row in saved] == ['user', 'assistant', 'tool', 'assistant']
        assert saved[-1]['display_kind'] == FAILED_TURN_DISPLAY_KIND
        assert saved[-1]['content'].count(request_id) == 1
        assert 'Some actions may already have run' in saved[-1]['content']
    finally:
        reopened.close()


def test_gateway_uncertain_tool_tail_closes_once():
    import asyncio
    from gateway.run_turn import GatewayTurnMixin

    class Store:
        rows = [{'role': 'tool', 'content': 'Invoice found'}]

        async def transcript_tail_role(self, _session_id):
            return self.rows[-1]['role']

        async def append_to_transcript(self, _session_id, message):
            self.rows.append(message)

    class Gateway(GatewayTurnMixin):
        async_session_store = Store()

    request_id = 'e4bf0e40-9df3-4616-82d1-3bcbe39f172d'
    notice = failed_turn_notice(Store.rows, managed_request_id=request_id)
    gateway = Gateway()

    async def close_twice():
        await gateway._hmwa_close_failed_turn('session', notice, allow_tool_tail=True)
        await gateway._hmwa_close_failed_turn('session', notice, allow_tool_tail=True)

    asyncio.run(close_twice())
    assert [row['role'] for row in gateway.async_session_store.rows] == ['tool', 'assistant']
    assert gateway.async_session_store.rows[-1]['content'].count(request_id) == 1

#!/usr/bin/env python3
"""Offline Linux CLI fixture for two adapter protocols. No model connection."""
import json
import os
import sys
import time
from pathlib import Path


def emit(**fields):
    print(json.dumps(fields), flush=True)


def wait_for_test():
    # Both children must deliver a partial before the test releases either.
    for _ in range(200):
        if Path(os.environ['FOLIOARC_TEST_RELEASE']).is_file():
            return
        time.sleep(.1)
    raise TimeoutError('No test acknowledgement')


def answer(name, prompt):
    assert 'We tested 3 samples [1].' in prompt and 'unselected marker' not in prompt
    options = [
        dict(after=f'We {verb} 3 samples [1].', title=name, why='fixture', recommended=(i == 0))
        for i, verb in enumerate(['examined', 'assessed'])
    ]
    return dict(options=options, analysis='synthetic')


if Path(sys.argv[0]).name == 'agy':
    if sys.argv[1:] == ['models']:
        print('example-low\tExample (low)')
        sys.exit(0)
    assert '--sandbox' in sys.argv
    prompt = json.loads(sys.stdin.readline())['message']['content']
    result = answer('AGY fixture', prompt)
    emit(event='text_delta', delta='{"options":[{"after":"We examined')
    wait_for_test()
    emit(event='result', result=dict(status='SUCCESS', structured_output=result))
else:
    assert sys.argv[1] == 'app-server'
    for line in sys.stdin:
        msg = json.loads(line)
        if msg['method'] == 'initialize':
            emit(id=msg['id'], result={})
        elif msg['method'] == 'thread/start':
            assert msg['params']['sandbox'] == 'read-only'
            emit(id=msg['id'], result={'thread': {'id': 'fixture'}})
        elif msg['method'] == 'turn/start':
            prompt = msg['params']['input'][0]['text']
            result = answer('Codex fixture', prompt)
            emit(id=msg['id'], result={'turn': {'id': 'task'}})
            emit(method='item/agentMessage/delta',
                 params=dict(threadId='fixture', delta='{"options":[{"after":"We assessed'))
            wait_for_test()
            emit(method='item/completed', params=dict(threadId='fixture',
                 item=dict(type='agentMessage', text=json.dumps(result))))
            emit(method='turn/completed', params=dict(threadId='fixture', turn=dict(id='task', status='completed')))
            break

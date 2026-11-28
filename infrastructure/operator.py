"""Resolve literal Make choices through explicit values or the controlling terminal.

The terminal/menu implementation is adapted from agent-mail/tools/repo_operator.py
(_terminal and _ask). Empty answers cancel, as in llm-systemd/tools/engine_selection.py.
"""

import io
import os


class InputError(ValueError):
    """An operator choice is missing, cancelled or invalid."""


def ask(name, *, choices=(), guidance=None):
    """Read a numbered choice or a literal value without consuming piped stdin."""

    try:
        terminal = io.TextIOWrapper(io.FileIO('/dev/tty', 'r+'), encoding='utf-8',
                                    line_buffering=True, write_through=True)
    except OSError as error:
        raise InputError(
            f'Supply {name}=<value> on the make command line; no terminal is available.'
        ) from error

    with terminal:
        if guidance:
            print(guidance, file=terminal)

        if choices:
            print(f'Select {name}:', file=terminal)

            for (number, (value, description)) in enumerate(choices, 1):
                print(f'  {number}) {value}  {description}', file=terminal)

            print(f'Choice [1-{len(choices)}; Enter cancels]: ', end='', file=terminal, flush=True)
        else:
            print(f'{name} (Enter cancels): ', end='', file=terminal, flush=True)

        answer = terminal.readline().rstrip('\r\n')

        if not answer:
            raise InputError(f'{name} selection cancelled; no value was chosen.')

        if choices:
            for (number, (value, _)) in enumerate(choices, 1):
                if answer == str(number):
                    return value

            raise InputError(f'{name} selection must be one listed number.')

        return answer


def explicit(name):
    """Read only the internal input captured by Make, retaining explicit emptiness."""
    value = os.environ.get(f'NMR_INPUT_{name}')

    if value == '':
        raise InputError(f'{name} cannot be empty; omit it to choose interactively.')

    return value


def choose(name, *, choices=(), guidance=None):
    supplied = explicit(name)

    return supplied if supplied is not None else ask(name, choices=choices, guidance=guidance)

#!/bin/zsh
# Launch the operator console and its read-only front three-quarter view.
set -eu
exec "${0:A:h}/HUA-Console.command" --spectator 2 "$@"

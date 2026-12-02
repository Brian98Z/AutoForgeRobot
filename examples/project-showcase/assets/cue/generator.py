import json
import sys
import re

def main():
    try:
        input_data = sys.stdin.read()
    except Exception:
        print(json.dumps({"error": 1}))
        return

    try:
        payload = json.loads(input_data)
    except json.JSONDecodeError:
        print(json.dumps({"error": 1}))
        return

    if not isinstance(payload, dict) or "program" not in payload:
        print(json.dumps({"error": 1}))
        return

    program = payload["program"]
    if not isinstance(program, str):
        print(json.dumps({"error": 1}))
        return

    lines = program.split("\n")
    events = []
    current_time = 0
    error_line = None

    # Regex for valid lamp identifier
    lamp_pattern = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
    # Regex for valid decimal integer (optional leading zeros allowed, no trailing)
    # Must be 0..100. ASCII decimal.
    int_pattern = re.compile(r"^[0-9]+$")

    for line_num, line in enumerate(lines, start=1):
        if error_line is not None:
            # Discard partial events on invalid line
            break

        # Strip whitespace
        stripped = line.strip()

        # Blank line
        if not stripped:
            continue

        # Whole-line comment
        if stripped.startswith("#"):
            continue

        # Split into tokens
        tokens = stripped.split()

        # Check command arity
        if len(tokens) < 1:
            error_line = line_num
            continue

        cmd = tokens[0]

        if cmd == "WAIT":
            if len(tokens) != 2:
                error_line = line_num
                continue
            ms_str = tokens[1]
            if not int_pattern.match(ms_str):
                error_line = line_num
                continue
            ms = int(ms_str)
            if ms < 0:
                error_line = line_num
                continue
            current_time += ms

        elif cmd == "SET":
            if len(tokens) != 3:
                error_line = line_num
                continue
            lamp = tokens[1]
            level_str = tokens[2]

            if not lamp_pattern.match(lamp):
                error_line = line_num
                continue
            if not int_pattern.match(level_str):
                error_line = line_num
                continue
            level = int(level_str)
            if level < 0 or level > 100:
                error_line = line_num
                continue

            # Emit event at current time
            events.append([current_time, lamp, level])

        else:
            # Unknown command
            error_line = line_num
            continue

    if error_line is not None:
        print(json.dumps({"error": error_line}))
    else:
        print(json.dumps({"events": events, "end_ms": current_time}))

if __name__ == "__main__":
    main()
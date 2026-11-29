#!/usr/bin/env python3
"""
Hack Assembler (Part B - Capstone Project)
Personal number K = 34 (K mod 3 = 1):
  Extra feature: For any invalid line, print a clear error message with the
  original source line number (e.g. "Line 7: invalid instruction") instead of
  crashing.

Usage:
    python assembler.py <input.asm> [output.hack]
"""

import os
import re
import sys

SYMBOL_RE = re.compile(r"^[A-Za-z_.$:][A-Za-z0-9_.$:]*$")

PREDEFINED_SYMBOLS = {
    "SP": 0,
    "LCL": 1,
    "ARG": 2,
    "THIS": 3,
    "THAT": 4,
    "SCREEN": 16384,
    "KBD": 24576,
    **{f"R{i}": i for i in range(16)},
}

COMP_TABLE = {
    # a = 0
    "0":   "0101010",
    "1":   "0111111",
    "-1":  "0111010",
    "D":   "0001100",
    "A":   "0110000",
    "!D":  "0001101",
    "!A":  "0110001",
    "-D":  "0001111",
    "-A":  "0110011",
    "D+1": "0011111",
    "A+1": "0110111",
    "D-1": "0001110",
    "A-1": "0110010",
    "D+A": "0000010",
    "D-A": "0010011",
    "A-D": "0000111",
    "D&A": "0000000",
    "D|A": "0010101",
    # a = 1
    "M":   "1110000",
    "!M":  "1110001",
    "-M":  "1110011",
    "M+1": "1110111",
    "M-1": "1110010",
    "D+M": "1000010",
    "D-M": "1010011",
    "M-D": "1000111",
    "D&M": "1000000",
    "D|M": "1010101",
}

DEST_TABLE = {
    "":    "000",
    "M":   "001",
    "D":   "010",
    "MD":  "011",
    "A":   "100",
    "AM":  "101",
    "AD":  "110",
    "AMD": "111",
}

JUMP_TABLE = {
    "":    "000",
    "JGT": "001",
    "JEQ": "010",
    "JGE": "011",
    "JLT": "100",
    "JNE": "101",
    "JLE": "110",
    "JMP": "111",
}


class AssemblyError(Exception):
    """Raised when a source line contains invalid Hack assembly syntax."""

    def __init__(self, line_num: int, detail: str = "invalid instruction"):
        self.line_num = line_num
        self.detail = detail
        super().__init__(f"Line {line_num}: {detail}")


def strip_line(raw_line: str) -> str:
    """Remove comments and all whitespace from a Hack assembly line."""
    no_comment = raw_line.split("//", 1)[0]
    return "".join(no_comment.split())


def first_pass(raw_lines: list[str]) -> tuple[dict[str, int], list[tuple[int, str]], list[str]]:
    """
    First reading:
      - Strip comments and blank lines.
      - Record label declarations (LABEL) -> ROM address.
      - Validate label syntax and return cleaned instruction lines with line numbers.
    """
    symbols = dict(PREDEFINED_SYMBOLS)
    instructions: list[tuple[int, str]] = []
    errors: list[str] = []
    rom_address = 0

    for line_num, raw in enumerate(raw_lines, start=1):
        cleaned = strip_line(raw)
        if not cleaned:
            continue

        if cleaned.startswith("(") or cleaned.endswith(")"):
            if not (cleaned.startswith("(") and cleaned.endswith(")")):
                errors.append(f"Line {line_num}: invalid instruction (malformed label '{cleaned}')")
                continue
            label = cleaned[1:-1]
            if not SYMBOL_RE.match(label):
                errors.append(f"Line {line_num}: invalid instruction (invalid label name '{label}')")
                continue
            if label not in symbols:
                symbols[label] = rom_address
            continue

        instructions.append((line_num, cleaned))
        rom_address += 1

    return symbols, instructions, errors


def encode_a_instruction(line_num: int, operand: str, symbols: dict[str, int], next_var_addr: int) -> tuple[str, int]:
    """Encode an A-instruction (@value or @symbol) into a 16-bit binary string."""
    if not operand:
        raise AssemblyError(line_num, "invalid instruction (missing A-instruction target after '@')")

    if operand.isascii() and operand.isdigit():
        value = int(operand)
        if value < 0 or value > 32767:
            raise AssemblyError(line_num, f"invalid instruction (address {value} out of range 0..32767)")
        return "0" + format(value, "015b"), next_var_addr

    if not SYMBOL_RE.match(operand):
        raise AssemblyError(line_num, f"invalid instruction (invalid symbol '{operand}')")

    if operand not in symbols:
        symbols[operand] = next_var_addr
        next_var_addr += 1

    return "0" + format(symbols[operand], "015b"), next_var_addr


def encode_c_instruction(line_num: int, inst: str) -> str:
    """Encode a C-instruction ([dest=]comp[;jump]) into a 16-bit binary string."""
    if ";" in inst:
        left, jump = inst.split(";", 1)
        if not jump or ";" in jump:
            raise AssemblyError(line_num, f"invalid instruction (bad jump syntax in '{inst}')")
    else:
        left, jump = inst, ""

    if "=" in left:
        dest, comp = left.split("=", 1)
        if not dest or "=" in comp:
            raise AssemblyError(line_num, f"invalid instruction (bad assignment syntax in '{inst}')")
    else:
        dest, comp = "", left

    if comp not in COMP_TABLE or dest not in DEST_TABLE or jump not in JUMP_TABLE:
        raise AssemblyError(line_num, f"invalid instruction ('{inst}')")

    return "111" + COMP_TABLE[comp] + DEST_TABLE[dest] + JUMP_TABLE[jump]


def assemble_lines(raw_lines: list[str]) -> tuple[list[str], list[str]]:
    """Run both passes on assembly lines and return (binary_lines, errors)."""
    symbols, instructions, errors = first_pass(raw_lines)
    binary_lines: list[str] = []
    next_var_addr = 16

    for line_num, inst in instructions:
        try:
            if inst.startswith("@"):
                bits, next_var_addr = encode_a_instruction(line_num, inst[1:], symbols, next_var_addr)
            else:
                bits = encode_c_instruction(line_num, inst)
            binary_lines.append(bits)
        except AssemblyError as err:
            errors.append(str(err))

    return binary_lines, errors


def assemble_file(input_path: str, output_path: str | None = None) -> int:
    """Assemble an .asm file to a .hack file. Returns process exit code."""
    if not os.path.isfile(input_path):
        print(f"Error: input file not found: {input_path}")
        return 1

    if output_path is None:
        base, ext = os.path.splitext(input_path)
        output_path = f"{base}.hack" if ext.lower() == ".asm" else f"{input_path}.hack"

    try:
        with open(input_path, "r", encoding="utf-8") as f:
            raw_lines = f.readlines()
    except OSError as exc:
        print(f"Error: could not read '{input_path}': {exc}")
        return 1

    binary_lines, errors = assemble_lines(raw_lines)
    if errors:
        for err in errors:
            print(err)
        return 1

    try:
        with open(output_path, "w", encoding="utf-8", newline="\n") as f:
            if binary_lines:
                f.write("\n".join(binary_lines) + "\n")
    except OSError as exc:
        print(f"Error: could not write '{output_path}': {exc}")
        return 1

    print(f"Assembled {len(binary_lines)} instructions -> {output_path}")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2 or len(argv) > 3:
        print("Usage: python assembler.py <input.asm> [output.hack]")
        return 1

    input_path = argv[1]
    output_path = argv[2] if len(argv) == 3 else None
    return assemble_file(input_path, output_path)


if __name__ == "__main__":
    sys.exit(main(sys.argv))

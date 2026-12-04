from abc import abstractmethod
import argparse


class LinePart:
    def __init__(self, value: str, is_symbol: bool, is_label: bool):
        self.value = value
        self.is_symbol = is_symbol
        self.is_label = is_label


class Line:
    def __init__(self, line_num: int, assembly_text: str):
        self.line_num = line_num
        self.assembly_text = assembly_text
        self.assembly_parts: list[LinePart] = []
        self.assembly_parts_symbols_replaced: list[LinePart] = []
        self.machine_code_parts: list[LinePart] = []

        self.parse()

    @property
    def assembly(self):
        return self.assembly_text

    @property
    def machine_code(self):
        return "".join(part.value for part in self.machine_code_parts)

    @abstractmethod
    def parse(self):
        raise NotImplementedError

    def replace_symbols_with_values(self, symbol_table):
        assembly_parts_symbols_replaced = []
        for part in self.assembly_parts:
            new_value = symbol_table[part.value] if part.is_symbol else part.value
            assembly_parts_symbols_replaced.append(
                LinePart(value=new_value, is_symbol=False, is_label=False)
            )
        self.assembly_parts_symbols_replaced = assembly_parts_symbols_replaced

    @abstractmethod
    def translate_to_machine_code(self):
        raise NotImplementedError


class LabelCommand(Line):
    def __init__(self, line_num: int, assembly_text: str):
        super().__init__(line_num, assembly_text)

    def parse(self):
        parts = self.assembly_text[0], self.assembly_text[1:-1], self.assembly_text[-1]
        assert parts[0] == "("
        assert parts[2] == ")"
        self.assembly_parts = [LinePart(value=parts[1], is_symbol=True, is_label=True)]

    def translate_to_machine_code(self):
        return


class AInstruction(Line):
    def __init__(self, line_num: int, assembly_text: str):
        super().__init__(line_num, assembly_text)

    def parse(self):
        parts = self.assembly_text[0], self.assembly_text[1:]
        assert parts[0] == "@"
        is_symbol = not parts[1].isnumeric()
        self.assembly_parts = [LinePart(value=parts[1], is_symbol=is_symbol, is_label=False)]

    def translate_to_machine_code(self):
        self.machine_code_parts.append(
            LinePart(
                value=f"0{int(self.assembly_parts_symbols_replaced[0].value):0>15b}",
                is_symbol=False,
                is_label=False
            )
        )


class CInstruction(Line):
    def __init__(self, line_num, assembly_text):
        super().__init__(line_num, assembly_text)

    def parse(self):
        parts = self.assembly_text.split("=")

        # dest = comp (; jump)
        if len(parts) > 1:
            self.assembly_parts = [
                LinePart(value=parts[0], is_symbol=False, is_label=False), # dest
                LinePart(value=parts[1], is_symbol=False, is_label=False), # comp
                LinePart(value="", is_symbol=False, is_label=False)        # jump
            ]

        # (dest =) comp ; jump
        else:
            parts = self.assembly_text.split(";")
            self.assembly_parts = [
                LinePart(value="", is_symbol=False, is_label=False),       # dest
                LinePart(value=parts[0], is_symbol=False, is_label=False), # comp
                LinePart(value=parts[1], is_symbol=False, is_label=False)  # jump
            ]

    def translate_to_machine_code(self):
        dest_part, comp_part, jump_part = self.assembly_parts_symbols_replaced
        # Fixed "111" prefix for all C-instructions
        self.machine_code_parts.append(LinePart(value="111", is_symbol=False, is_label=False))
        self.machine_code_parts.append(LinePart(value=self.translate_comp(comp_part.value), is_symbol=False, is_label=False))
        self.machine_code_parts.append(LinePart(value=self.translate_dest(dest_part.value), is_symbol=False, is_label=False))
        self.machine_code_parts.append(LinePart(value=self.translate_jump(jump_part.value), is_symbol=False, is_label=False))

    def translate_dest(self, dest_value: str) -> str:
        table = {
            "":    0,
            "M":   1,
            "D":   2,
            "MD":  3,
            "A":   4,
            "AM":  5,
            "AD":  6,
            "AMD": 7,
        }

        return f"{table[dest_value]:0>3b}"

    def translate_comp(self, comp_value: str) -> str:
        # There must be a more intelligent way to do this
        # but this seemed straightforward enough
        table = {
            "0": "0101010",
            "1": "0111111",
            "-1": "0111010",
            "D": "0001100",
            "A": "0110000",
            "M": "1110000",
            "!D": "0001101",
            "!A": "0110001",
            "!M": "1110001",
            "-D": "0001111",
            "-A": "0110011",
            "-M": "1110011",
            "D+1": "0011111",
            "A+1": "0110111",
            "M+1": "1110111",
            "D-1": "0001110",
            "A-1": "0110010",
            "M-1": "1110010",
            "D+A": "0000010",
            "D+M": "1000010",
            "D-A": "0010011",
            "D-M": "1010011",
            "A-D": "0000111",
            "M-D": "1000111",
            "D&A": "0000000",
            "D&M": "1000000",
            "D|A": "0010101",
            "D|M": "1010101",
        }

        return table[comp_value]

    def translate_jump(self, jump_value: str) -> str:
        table = {
            "":    0,
            "JGT": 1,
            "JEQ": 2,
            "JGE": 3,
            "JLT": 4,
            "JNE": 5,
            "JLE": 6,
            "JMP": 7,
        }

        return f"{table[jump_value]:0>3b}"


class Program:
    def __init__(self, assembly: list[str]):
        self.assembly = assembly

    def get_machine_code_from_assembly(self):
        # Prepare symbol table
        symbol_table = {
            "SP": 0,
            "LCL": 1,
            "ARG": 2,
            "THIS": 3,
            "THAT": 4,
            "SCREEN": 16384,
            "KBD": 24576,
        }
        for i in range(16):
            symbol_table[f"R{i}"] = i

        # Parse each line
        line_num = 0  # For assigning instruction numbers to labels
        lines: list[Line] = []
        for line in self.assembly:

            # Comment
            if line.startswith("//"):
                continue  # Ignore comments

            # Label
            if line.startswith("("):
                lines.append(LabelCommand(line_num, line))
                continue

            # A-instruction
            if line.startswith("@"):
                lines.append(AInstruction(line_num, line))

            # C-instruction
            else:
                lines.append(CInstruction(line_num, line))

            line_num += 1

        # Assign values to symbols (first labels, then variables)
        START_SYMBOL_ADDRESS = 16
        new_symbols_so_far = 0
        for line in lines:
            for part in line.assembly_parts:
                if part.is_symbol and part.is_label:
                        symbol_table[part.value] = line.line_num

        for line in lines:
            for part in line.assembly_parts:
                    if part.is_symbol and part.value not in symbol_table.keys():
                        symbol_table[part.value] = START_SYMBOL_ADDRESS + new_symbols_so_far
                        new_symbols_so_far += 1

        # Replace symbols with values
        for line in lines:
            line.replace_symbols_with_values(symbol_table)

        for line in lines:
            line.translate_to_machine_code()

        return [line.machine_code for line in lines]


def get_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("assembly_file")
    parser.add_argument("output_file")
    return parser.parse_args()


def get_assembly_lines(filename: str) -> list[str]:
    """Get all lines from the file, removing any surrounding whitespace."""
    with open(filename, "r", encoding="utf-8") as assembly_file:
        lines = assembly_file.readlines();
        nonempty_assembly_lines = []
        for line in lines:
            new_line = line.strip()
            if new_line:
                nonempty_assembly_lines.append(new_line)

        return nonempty_assembly_lines


def write_machine_code_to_file(machine_code: list[str], filename: str) -> None:
    """Write all machine code lines to a file."""
    with open(filename, "w", encoding="utf-8") as machine_code_file:
        for line in machine_code:
            if line:
                machine_code_file.write(line)
                machine_code_file.write("\n")


if __name__ == "__main__":
    args = get_args()
    assembly_lines = get_assembly_lines(args.assembly_file)
    program = Program(assembly_lines)
    machine_code = program.get_machine_code_from_assembly()
    write_machine_code_to_file(machine_code, args.output_file)

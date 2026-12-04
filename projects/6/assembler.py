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

        self.parse(assembly_text)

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
                LinePart(value=new_value, is_symbol=False)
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
        return ""


class AInstruction(Line):
    def __init__(self, line_num: int, assembly_text: str):
        super().__init__(line_num, assembly_text)

    def parse(self):
        parts = self.assembly_text[0], self.assembly_text[1:]
        assert parts[0] == "@"
        is_symbol = not parts[1].isnumeric()
        self.assembly_parts = [LinePart(value=parts[1], is_symbol=is_symbol, is_label=False)]

    def translate_to_machine_code(self):
        ...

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
        ...


class Program:
    def __init__(self, assembly: list[str]):
        self.assembly = assembly

    def get_machine_code_from_assembly(self):
        line_num = 0  # For assigning instruction numbers to labels
        symbol_table = {}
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

        # Assign values to symbols (labels and nonlabels)
        START_SYMBOL_ADDRESS = 16
        new_symbols_so_far = 0
        for line in lines:
            for part in line.assembly_parts:
                if part.is_symbol:
                    if part.is_label:
                        symbol_table[part.value] = line.line_num + 1
                    elif part.value not in symbol_table.values():
                        symbol_table[part.value] = START_SYMBOL_ADDRESS + new_symbols_so_far
                        new_symbols_so_far += 1

        # Replace symbols with values
        for line in lines:
            line.replace_symbols_with_values(symbol_table)

        for line in lines:
            line.translate_to_machine_code()

def get_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("assembly_file")
    parser.add_argument("output_file")
    return parser.parse_args()


def get_assembly_lines(filename: str) -> list[str]:
    """Get all lines from the file, removing any surrounding whitespace."""
    with open(filename, "r", encoding="utf-8") as assembly_file:
        lines = assembly_file.readlines();
        return [line.strip() for line in lines]


if __name__ == "__main__":
    args = get_args()
    assembly_lines = get_assembly_lines(args.assembly_file)

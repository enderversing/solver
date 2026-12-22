from typing import NamedTuple, Tuple


def parse_cnf_file(file_path: str):
    """
    Parses a .cnf DIMACS file and returns the raw data.
    Returns: (variables_tuple, clauses_tuple)
    """
    with open(file_path, 'r') as f:
        lines = f.readlines()

    num_vars = 0
    raw_literals = []

    for line in lines:
        line = line.strip()
        if not line or line.startswith('c'):
            continue
        if line.startswith('p'):
            parts = line.split()
            num_vars = int(parts[2])
            continue

        nums = line.split()
        for n in nums:
            if n != '0' and n != '%':
                raw_literals.append(int(n))

    variables = tuple(f"v{i:02d}" for i in range(1, num_vars + 1))

    clauses_list = []
    for i in range(0, len(raw_literals), 3):
        chunk = raw_literals[i:i+3]
        if len(chunk) == 3:
            clause = tuple(
                f"v{abs(lit):02d}" if lit > 0 else f"~v{abs(lit):02d}"
                for lit in chunk
            )
            clauses_list.append(clause)

    return variables, tuple(clauses_list)

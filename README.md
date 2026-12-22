# CSP Solver

This repository contains an implementation of a 3-SAT solver based on the concept of local consistency found in Rina Dechter and Martin C. Cooper's research.

## Objective
The goal of this project is to verify the theoretical complexity and soundness of the algorithm. Based on my analysis, the algorithm appears to have the following complexities (for a 3-SAT formula with $n$ variables):
- Time Complexity: $O(n^6)$
- Space Complexity: $O(n^5)$

As for soundness, the entire concept of the algorithm is based on Theorem 3.1 of "From local to global consistency" by Rina Dechter. The idea is that local consistency can guarantee global consistency.

## The Problem: Memory Bottleneck
Despite my theoretical analysis, the actual code is hitting a memory wall. While the solver works correctly on small instances, it consistently crashes when the number of variables, $n$, exceeds 20.

Given that $20^5$ is relatively small, this behavior suggests one of two things:
1. There is a hidden exponential growth factor in my code that I have overlooked.
2. There is a significant implementation error or memory leak in my code.

## Request for Review
I am looking for feedback that will help me identify the discrepancy between theory and practice. Specifically:
- Can you find a step in the code where the time or space complexity becomes exponential?
- Is the algorithm fundamentally unsound for certain 3-SAT formulas?
- Are there more efficient ways to handle the algorithm's space requirements?

## How to Run

```bash
$ git clone https://github.com/enderversing/solver.git
$ cd solver
$ python3 -m venv env
$ source env/bin/activate
$ pip install -r requirements.txt
$ python3 tests.py
```

## References
- From local to global consistency (Theorem 3.1), Dechter
- An Optimal k-consistency Algorithm, Cooper

## Thanks

If you feel like helping me debug this, I am so grateful. Thanks for your time!

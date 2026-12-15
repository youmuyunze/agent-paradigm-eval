def transpose(matrix):
    return [list(row) for row in zip(*matrix)]


def multiply(a, b):
    rows = len(a)
    cols = len(b[0])
    return [
        [sum(a[i][k] * b[k][j] for k in range(rows)) for j in range(cols)]
        for i in range(rows)
    ]

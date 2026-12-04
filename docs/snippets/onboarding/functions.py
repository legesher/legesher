# Build the start of the Fibonacci sequence.
def fibonacci(count):
    """Return the first count Fibonacci numbers."""
    values = [0, 1]
    while len(values) < count:
        values.append(values[-1] + values[-2])
    return values[:count]


print(fibonacci(8))

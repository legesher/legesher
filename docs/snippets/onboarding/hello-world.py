# Say hello to someone by name.
def greet(name):
    """Print a greeting for the given name."""
    try:
        print("Hello, " + name)
    except TypeError:
        print("Please pass a string")


greet("world")

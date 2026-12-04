# Say whether each number from 1 to 5 is even or odd, then count up in threes.
for number in range(1, 6):
    if number % 2 == 0:
        print(number, "is even")
    else:
        print(number, "is odd")

total = 0
while total < 10:
    total = total + 3
print("total:", total)

from fizz import fizzbuzz_list


def test_fizzbuzz():
    assert fizzbuzz_list(15)[14] == "FizzBuzz"
    assert fizzbuzz_list(5) == ["1", "2", "Fizz", "4", "Buzz"]

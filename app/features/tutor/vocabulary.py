"""Words the code-level scope check recognises.

A learner's message is treated as clearly in scope only when it is made of these words
(everyday helper words plus the maths of this chapter). Anything else is either refused by
code or handed to the classifier. Keeping this as a plain list makes the rule easy to audit.
"""

HELPER_WORDS = frozenset(
    """
    a about above after again all also am an and another any are aren't as at be because been
    before begin below bit both but by can can't cannot could couldn't did didn't different
    do does doesn't doing done don't each easier easy either else end enough even ever every
    exactly example explain feel feeling few find first for from get gets getting give given
    go goes going gone good got had hard harder has have haven't he help her here hi him his how i
    i'd i'll i'm i've idea if in instead into is isn't it it's its just keep kind know last
    later learn least left less let let's like little look lost made make makes many may maybe
    me mean means meant might mine mistake more most much must my need never new next no
    none not nothing now of off ok okay on once one only or other our out over own part
    please put quite rather really right same say see seem seems shall she should show
    simple since so some something sorry start step steps still stuck such sure take tell
    than thank thanks that that's the their them then there these they thing things think
    this those though thought through time to too took tried try trying understand until
    up us use used using very want was wasn't way we well went were what what's when where
    whether which while who whole why will with without won't work worked working works
    would wrong yes yet you you're your
    answer answers question questions problem problems sum sums hint hints lesson lessons
    chapter chapters topic picture pictures diagram model method methods rule rules trick
    tricks shortcut shortcuts check checking solve solved solving calculate calculating
    write written wrote read reading correct incorrect confused confusing confuse clear
    unclear practice practise exercise test exam class teacher book textbook page formula
    said says told taught guess guessed remember forgot forget imagine picture think
    quick quickly slow slowly fast faster tell explain explained explanation
    here's there's can anyone someone give gave hello hey small big simpler
    working workings differently clue clues example examples miss missing missed wrong
    remind reminder remember remembered earlier store stored value values found before
    previous forgot
    line lines top bottom stage screen button box boxes click tap
    """.split()
)

MATHS_WORDS = frozenset(
    """
    square squares squared squaring root roots cube cubes cubed cubing exponent exponents
    power powers base bases index indices prime primes composite factor factors factorise
    factorize factorisation factorization pair pairs paired pairing triple triples triplet
    triplets pythagorean pythagoras number numbers digit digits unit units ones tens hundreds
    thousands zero zeros odd even whole natural integer integers fraction fractions decimal
    decimals point places place negative positive minus plus times multiply multiplied
    multiplying multiplication divide divided dividing division divisible divisibility add
    added adding addition subtract subtracted subtracting subtraction sum product difference
    quotient remainder equal equals equation equations perfect tile tiles grid row rows
    column columns side sides area perimeter length edge edges layer layers pattern patterns
    estimate estimating estimation between nearest smallest largest biggest greatest bigger
    smaller greater long standard form law laws value values result total count counting
    bar bars bring down double doubled doubling half halve halving twice itself group groups
    grouping three threes two twos four five six seven eight nine ten eleven twelve hundred
    thousand million tree ladder lonely partner term terms middle consecutive expand
    simplify evaluate maths math mathematics arithmetic algebra sign symbol bracket brackets
    reciprocal inverse smallest multiple multiples lcm common story word volume
    """.split()
)

KNOWN_WORDS = HELPER_WORDS | MATHS_WORDS
_SUFFIXES = ("'s", "ing", "ed", "es", "s", "ly", "er", "est")


def is_known(word: str) -> bool:
    if word in KNOWN_WORDS or len(word) == 1:
        return True
    return any(
        word.endswith(suffix) and word[: -len(suffix)] in KNOWN_WORDS for suffix in _SUFFIXES
    )


def unknown_words(text: str) -> list[str]:
    import re

    return [w for w in re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower()) if not is_known(w)]

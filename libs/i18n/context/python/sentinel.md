# Python Builtin Type: `sentinel` - Translation Brief (Tier 1)

**Category:** builtin_type
**Type:** noun
**Python Version:** 3.15+
**Difficulty:** HARD

---

## Quick Summary

The `sentinel` type creates a unique marker object with a name, for example `MISSING = sentinel("MISSING")`. A sentinel is a special value that stands for "nothing was given here", used where `None` cannot do that job because `None` is itself a valid value. Each sentinel is distinct from every other object and is compared with `is`.

---

## Code Examples FIRST (Learn by Seeing)

### Example 1: Minimal Usage

```python
MISSING = sentinel("MISSING")
print(MISSING)   # Output: MISSING
```

**What this does:** `sentinel("MISSING")` creates one unique object whose printed form is its name. The program keeps it in a constant and refers to that constant everywhere.

### Example 2: Common Pattern

```python
MISSING = sentinel("MISSING")

def get_setting(name, default=MISSING):
    settings = {"volume": None}
    if name in settings:
        return settings[name]
    if default is MISSING:
        raise KeyError(name)
    return default

print(get_setting("volume"))          # Output: None (a real stored value)
print(get_setting("colour", "red"))   # Output: red
```

**What this does:** The function must tell "the caller passed no default" apart from "the caller passed `None`". A sentinel as the default value makes that possible, because no caller can pass it by accident.

### Example 3: Edge Case

```python
END = sentinel("END")
STOP = sentinel("END")

print(END is STOP)   # Output: False (each call creates a new, distinct object)
print(bool(END))     # Output: True
```

**What this shows:** Two sentinels are different objects even with the same name. A sentinel is identified by identity (`is`), never by its name or its truth value.

---

## Pattern Classification

**This term is:** TYPE CONSTRUCTOR (Marker Object)

**Similar terms in this pattern:**

1. `None` - The built-in "no value" object; a sentinel is used where `None` is not enough
2. `object` - Before 3.15, programs wrote `MISSING = object()` for the same purpose
3. `NotImplemented`, `Ellipsis` - Other single special marker values

**Pattern rule:** A type that creates marker objects is named with one noun for "marker" or "signal value", in the form the pack uses for other type names.

---

## Etymology (Brief)

**English Origin:** From Italian "sentinella", a soldier standing guard.

**Root meaning:** A guard posted at a boundary. In computing, a "sentinel value" is a special value placed to mark a boundary or an absence, such as the end of a list.

**Why Python uses this:** "Sentinel value" is the established computing term for a special value that signals "nothing here" or "stop here". The type that creates such values takes the term's name.

---

## Concept Explanation (Intermediate Level)

**What it does:**

Programs often need a value that means "no value was supplied". `None` usually serves, but not when `None` is a legitimate value that a caller may pass or a table may store. The traditional answer was `MISSING = object()`, which works but prints as an unreadable address and cannot be used clearly in type hints.

`sentinel(name)` creates the same kind of unique object with a readable name. The object does nothing by itself. Its whole purpose is to be recognized with `is`.

**Key behaviors:**

1. **Unique:** Every call returns a new object, different from all others.

2. **Named:** By default its printed form is the name it was given, so messages and debug output are readable.

3. **Compared by identity:** Code tests `value is MISSING`. Sentinels are true in a boolean test, so `if not value` does not detect them.

---

## Linguistic Form Recommendation

### Part of Speech

**In Python context:**

- **Grammatical role:** Noun (the kind of object created)
- **Action vs State:** THING - names what the object is
- **Temporal aspect:** None

### Recommended Form

**Primary recommendation:** Where the language's computing vocabulary has an established term for "sentinel value", use its noun. Otherwise use one short noun meaning "marker" or "signal value". A word for "guard" or "watchman" is right only where that is the term programmers in the language already use.

**Forms to AVOID:**

- ❌ The pack's word for `None`, or any word meaning "nothing" or "empty": a sentinel is a marker, not emptiness itself
- ❌ A military or security word where the language's programmers do not use it for this concept
- ❌ A word already used in the pack for another term (for example a word for "flag", "mark" or "label" that another builtin holds)
- ❌ A phrase of several words

---

## Ambiguity Resolution

**Does the English term have multiple meanings?**

YES

**If YES, identify the CORRECT meaning for Python:**

- ❌ Meaning 1: "A soldier on guard" (the original sense)
- ✅ Meaning 2: **A SPECIAL MARKER VALUE** (the computing sense: a value that signals absence or an end)
- ❌ Meaning 3: "A security or monitoring product" (many products carry the name)

**Example:**

English "sentinel" can mean:

1. "A sentinel stood at the gate" (a guard) ❌
2. "`default is MISSING` checks for the sentinel" (a marker value) ✅ **This is the Python meaning**
3. "The sentinel software raised an alert" (a monitoring tool) ❌

**Your translation should capture meaning #2: a unique value whose only job is to be recognized.**

---

## Cross-References (Consistency Requirements)

### Terms that MUST align linguistically

**If translating `sentinel`, check these translations:**

- [ ] `None` - Must be a different word; the two are used side by side
- [ ] `object` - A sentinel replaces the `object()` idiom; the words must differ
- [ ] `NotImplemented`, `Ellipsis` - Other marker values; must not share a word

**Consistency rule:**

The word must differ from every other word in the language pack. It names a type, so it follows the form the pack uses for type names such as `object` and `frozenset`.

### Functional relationships

**This term works WITH:**

1. **`is`**: The identity test that recognizes a sentinel

```python
MISSING = sentinel("MISSING")
value = MISSING
print(value is MISSING)
```

2. **Default arguments**: The most common place a sentinel appears

```python
MISSING = sentinel("MISSING")

def fetch(key, default=MISSING):
    return default
```

---

## Confidence Calibration

**Translation Difficulty: HARD**

### Why HARD for `sentinel`

- The computing sense has drifted far from the everyday word, and a literal translation ("guard soldier") can mislead
- Few languages have an established native term for "sentinel value"
- Natural candidates ("marker", "flag", "signal") may already be taken in the pack or mean something else in programming

**For this term:** HARD

**Rationale:** The right word depends on what programmers in the language actually call a sentinel value, which varies and is often an English loan.

**If your confidence doesn't match this assessment, FLAG FOR HUMAN REVIEW.**

---

## Translation Validation Checklist

**Before submitting your translation, verify:**

### 1. Concept Accuracy

- [ ] Means a special marker value, not emptiness and not a soldier (unless that is the established term)?
- [ ] Distinct in meaning from `None`?

### 2. Linguistic Correctness

- [ ] A noun in the form the pack uses for type names?
- [ ] Lowercase where the script has case?

### 3. Consistency

- [ ] Different from every other word in the language pack?
- [ ] Matches the language's computing usage where one exists?

### 4. Usability

- [ ] One word, as short as reads naturally?
- [ ] Easy to type on a standard keyboard for the language?

### 5. Cultural Appropriateness

- [ ] No offensive or alarming meaning in the target culture?
- [ ] Professional technical register?

### 6. Technical Compatibility

- [ ] A valid Python identifier in the language's script?
- [ ] No spaces or punctuation?

---

## Translation Output Format

**Your translation:**

```yaml
term: sentinel
language: <target-language-code>
translation: <recommended-term>
form: <word-form>
confidence: <high|medium|low>
```

**Rationale (2-3 sentences):**

Explain why the recommended term carries this concept's meaning in the target language, grounded in this brief's Concept Explanation and Ambiguity Resolution, never in another language's choice.

**Alternatives considered:**

List the candidate terms weighed in the target language and why each was rejected or kept.

**If confidence is not HIGH, explain:**

State what makes this term uncertain (no established native term, competing regional conventions, semantic gap) so review can prioritize it.

---

**Document Version:** 1.0 (Tier 1 - Concise Translation Brief)
**Last Updated:** 2026-12-14
**Purpose:** Optimized for AI translation models

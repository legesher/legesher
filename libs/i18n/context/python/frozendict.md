# Python Builtin Type: `frozendict` - Translation Brief (Tier 1)

**Category:** builtin_type
**Type:** noun (compound)
**Python Version:** 3.15+
**Difficulty:** MEDIUM

---

## Quick Summary

The `frozendict` type is an immutable dictionary: a mapping from keys to values that cannot be changed after it is created. It is to `dict` what `frozenset` is to `set`. When all of its keys and values are hashable, a `frozendict` is hashable too, so it can be a dictionary key or a member of a set.

---

## Code Examples FIRST (Learn by Seeing)

### Example 1: Minimal Usage

```python
settings = frozendict(theme="dark", size=12)
print(settings["theme"])   # Output: dark
print(len(settings))       # Output: 2
```

**What this does:** `frozendict()` builds a dictionary that can be read like any other. It accepts a mapping, an iterable of key and value pairs, or keyword arguments, as `dict()` does.

### Example 2: Common Pattern

```python
DEFAULTS = frozendict({"retries": 3, "timeout": 30})

def connect(options=DEFAULTS):
    # The shared default cannot be changed by accident
    return options["retries"], options["timeout"]

custom = DEFAULTS | {"timeout": 60}   # a new frozendict; DEFAULTS is unchanged
print(custom["timeout"])              # Output: 60
```

**What this does:** A constant table or a default argument is safe to share because nothing can modify it. Combining with `|` returns a new `frozendict`.

### Example 3: Edge Case

```python
point = frozendict(x=1, y=2)

# point["x"] = 5   # TypeError: 'frozendict' object does not support item assignment

cache = {point: "origin-ish"}          # hashable, so usable as a dictionary key
print(isinstance(point, dict))         # Output: False
```

**What this shows:** Assignment and deletion raise `TypeError`. A `frozendict` is not a subclass of `dict`; it is its own type with the reading methods only (`get`, `keys`, `values`, `items`, `copy`, `fromkeys`).

---

## Pattern Classification

**This term is:** TYPE CONSTRUCTOR (Immutable Collection)

**Similar terms in this pattern:**

1. `frozenset` - The immutable version of `set`; the direct model for this name
2. `dict` - The mutable mapping this type freezes
3. `tuple` - The immutable sequence

**Pattern rule:** An immutable collection type is named by combining the pack's "frozen" element with the pack's word for the base type. `frozendict` is built exactly as `frozenset` is.

---

## Etymology (Brief)

**English Origin:** Compound (frozen + dict)

**Root meaning:** "Frozen" means fixed in place, unchangeable. "dict" is Python's abbreviation of "dictionary", a collection of entries looked up by key.

**Why Python uses this:** Python already had `frozenset` for the immutable set. The same prefix on `dict` tells the reader at once that this is the immutable dictionary.

---

## Concept Explanation (Intermediate Level)

**What it does:**

A `frozendict` holds key and value pairs and keeps their insertion order, like `dict`. The difference is that nothing can be added, replaced or removed after creation. Every operation that would change a dictionary is absent or raises `TypeError`.

Because it cannot change, it can be hashed when its keys and values are hashable. That makes it usable as a key in another dictionary, as a member of a set, and as a safe constant shared between parts of a program.

**Key behaviors:**

1. **Immutable:** No item assignment, no deletion, no `update`, `pop` or `clear`.

2. **Hashable when its contents are:** `hash()` works if every key and every value is hashable; a list as a value makes it unhashable.

3. **A separate type:** Not a subclass of `dict`. `frozendict | mapping`, with the `frozendict` on the left, returns a new `frozendict`.

---

## Linguistic Form Recommendation

### Part of Speech

**In Python context:**

- **Grammatical role:** Compound noun (frozen + dictionary)
- **Action vs State:** STATE/THING - names what the object is
- **Temporal aspect:** Permanent immutability

### Recommended Form

**Primary recommendation:** Reuse the two elements the language pack already has. Take the element that expresses "frozen" in the pack's word for `frozenset`, and join it to the pack's word for `dict`, in the same order and with the same joining convention the pack uses for `frozenset`. Where the pack's `frozenset` has no separable "frozen" element (a single word, or a spelling of the English name), use the language's word for "frozen" or "immutable" with the pack's `dict` word, and flag the word for review.

**Forms to AVOID:**

- ❌ A new word for "frozen" or "immutable" that differs from the one in the pack's `frozenset`
- ❌ A different word for "dictionary" than the pack's `dict`
- ❌ The pack's `dict` word alone; the name must differ from the mutable type
- ❌ A long descriptive phrase ("dictionary that cannot be changed") where a compound exists

---

## Ambiguity Resolution

**Does the English term have multiple meanings?**

YES (the word "frozen" has multiple meanings)

**If YES, identify the CORRECT meaning for Python:**

- ❌ Meaning 1: "Physically frozen" (turned to ice)
- ✅ Meaning 2: **FIXED/UNCHANGEABLE** (cannot be modified)
- ❌ Meaning 3: "Stuck" (a program that stopped responding)

**Example:**

English "frozen" can mean:

1. "Frozen water" (ice) ❌
2. "`frozendict(a=1)` cannot be modified" (immutable) ✅ **This is the Python meaning**
3. "The screen is frozen" (not responding) ❌

**Your translation should capture meaning #2.** Whether the pack expresses it with a "frozen" metaphor or with a word for "immutable" or "fixed" was decided when `frozenset` was named. Follow that decision so the two types read as a pair.

---

## Cross-References (Consistency Requirements)

### Terms that MUST align linguistically

**If translating `frozendict`, check these translations:**

- [ ] `frozenset` - Must share the same "frozen" element, in the same position
- [ ] `dict` - Must share the same "dictionary" root
- [ ] `set` - Confirms which part of the `frozenset` word is the "frozen" element

**Consistency rule:**

`frozendict` is to `dict` as `frozenset` is to `set`. A reader who knows the pack's `frozenset` and `dict` should be able to predict this word. It must differ from every other word in the pack, including `frozenset` and `dict` themselves.

### Functional relationships

**This term works WITH:**

1. **`dict`**: Conversion in both directions

```python
frozen = frozendict({"a": 1})
editable = dict(frozen)
```

2. **`frozenset`**: The sibling immutable collection

```python
keys = frozenset(frozendict(a=1, b=2))
```

---

## Confidence Calibration

**Translation Difficulty: MEDIUM**

### Why MEDIUM for `frozendict`

- The word is derived from two words the pack already has, which removes most of the choice
- The joining order and convention must match the pack's `frozenset`
- Some packs abbreviate `dict` and some spell out "dictionary"; the compound follows the pack

**For this term:** MEDIUM

**Rationale:** The meaning is unambiguous once `frozenset` is understood. The care needed is in matching the existing pair exactly.

**If your confidence doesn't match this assessment, FLAG FOR HUMAN REVIEW.**

---

## Translation Validation Checklist

**Before submitting your translation, verify:**

### 1. Concept Accuracy

- [ ] Means an immutable dictionary?
- [ ] Clearly distinct from the mutable `dict`?

### 2. Linguistic Correctness

- [ ] Correct compound form and word order for the target language?
- [ ] Letter case as in the pack's `frozenset`?

### 3. Consistency

- [ ] Same "frozen" element as the pack's `frozenset`?
- [ ] Same "dictionary" root as the pack's `dict`?
- [ ] Same joining convention as the pack's `frozenset`?

### 4. Usability

- [ ] As short as the pack's own words allow?
- [ ] Easy to type on a standard keyboard for the language?

### 5. Cultural Appropriateness

- [ ] No offensive meaning in the target culture?
- [ ] Professional technical register?

### 6. Technical Compatibility

- [ ] A valid Python identifier in the language's script?
- [ ] No spaces or punctuation?

---

## Translation Output Format

**Your translation:**

```yaml
term: frozendict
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

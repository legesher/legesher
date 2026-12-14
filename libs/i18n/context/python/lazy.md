# Python Keyword: `lazy` - Translation Brief (Tier 1)

**Category:** keyword (soft keyword)
**Type:** adjective (modifier)
**Python Version:** 3.15+
**Difficulty:** MEDIUM

---

## Quick Summary

The `lazy` soft keyword marks an import as deferred: `lazy import json` binds the name `json` at once, but Python loads the module only when the name is first used. It is a keyword only directly before `import` or `from` at module scope; everywhere else `lazy` is an ordinary name.

---

## Code Examples FIRST (Learn by Seeing)

### Example 1: Minimal Usage

```python
lazy import json

print("started")            # json has not been loaded yet
print(json.dumps([1, 2]))   # first use: the module is loaded here
```

**What this does:** The import statement returns immediately. The work of finding and running the `json` module happens at the first use of the name, on the last line.

### Example 2: Common Pattern

```python
lazy from decimal import Decimal
lazy import statistics

def average(values):
    return statistics.mean(values)   # statistics loads on the first call

def price(text):
    return Decimal(text)             # decimal loads on the first call
```

**What this does:** A program that starts often and uses each dependency rarely pays for a module only when it is needed. Both forms are deferred: `lazy import ...` and `lazy from ... import ...`.

### Example 3: Edge Case

```python
lazy = 3          # allowed: outside an import statement, lazy is a normal name
print(lazy)

def load():
    import json   # a normal import; `lazy import json` here is a SyntaxError
    return json
```

**What this shows:** `lazy` is a soft keyword. It is reserved only before `import` or `from` at module scope. Python rejects a lazy import inside a function, inside a class body, inside a `try`/`except` block, and with `from ... import *`.

---

## Pattern Classification

**This term is:** IMPORT MODIFIER (soft keyword)

**Similar terms in this pattern:**

1. `async` - A modifier placed before another keyword (`async def`, `async for`)
2. `import`, `from` - The statements `lazy` modifies
3. `type`, `match`, `case`, `_` - The other soft keywords, reserved only in one position

**Pattern rule:** A modifier keyword is one short word that reads naturally directly before the pack's word for `import` and for `from`.

---

## Etymology (Brief)

**English Origin:** Old word for "unwilling to work", long used in computing in the term "lazy evaluation".

**Root meaning:** In computing, "lazy" means "done only when needed, not before". It carries no judgment about effort.

**Why Python uses this:** "Lazy evaluation", "lazy loading" and "lazy import" are established computing terms. The single word tells the reader that the import is postponed until first use.

---

## Concept Explanation (Intermediate Level)

**What it does:**

A normal `import` finds the module, runs its code and binds the name, all at the import statement. A lazy import binds the name to a placeholder and stops. The first time the program uses the name, Python performs the real import and replaces the placeholder with the module or object. After that there is no difference from a normal import.

The purpose is faster start-up and lower memory use: a module that a given run never touches is never loaded. An error in the imported module (for example, the module is not installed) appears at the first use, not at the import statement.

**Key behaviors:**

1. **Deferred, not skipped:** The import happens at first use. If the name is never used, the module is never loaded.

2. **Module scope only:** Allowed only in module-level code, including inside a module-level `if` or `with` block. Inside functions, classes and `try`/`except` blocks it is a syntax error, and so is `lazy from ... import *`.

3. **Soft keyword:** `lazy` stays usable as a variable, function or attribute name. Code that already uses the name `lazy` keeps working.

---

## Linguistic Form Recommendation

### Part of Speech

**In Python context:**

- **Grammatical role:** Adjective or adverb modifying the import statement
- **Action vs State:** MANNER - says how and when the import happens
- **Temporal aspect:** Postponed until first use

### Recommended Form

**Primary recommendation:** One short word meaning "deferred", "postponed" or "on demand", in the form the language uses for a modifier placed before a command. Where the language has an established computing term for "lazy evaluation" or "lazy loading", use the word from that term.

**Forms to AVOID:**

- ❌ A word that insults (idle, slothful, good-for-nothing) where the language's computing usage has a neutral term
- ❌ A phrase of several words; a modifier keyword is typed often and sits before another keyword
- ❌ A word meaning "slow": a lazy import is not slower, it is later

---

## Ambiguity Resolution

**Does the English term have multiple meanings?**

YES

**If YES, identify the CORRECT meaning for Python:**

- ❌ Meaning 1: "Unwilling to work" (a character trait)
- ✅ Meaning 2: **DEFERRED UNTIL NEEDED** (the computing sense, as in lazy evaluation)
- ❌ Meaning 3: "Slow" (taking a long time)

**Example:**

English "lazy" can mean:

1. "A lazy student" (unwilling to work) ❌
2. "`lazy import json` loads json when it is first used" (deferred) ✅ **This is the Python meaning**
3. "A lazy river" (slow-moving) ❌

**Your translation should capture meaning #2.** Many languages use their everyday word for "lazy" in computing as well, and that is a correct choice where it is the established term. Where it is not, a word meaning "deferred" or "on demand" is better than a literal one.

---

## Cross-References (Consistency Requirements)

### Terms that MUST align linguistically

**If translating `lazy`, check these translations:**

- [ ] `import` - `lazy` stands directly before it; the two words must read naturally together
- [ ] `from` - `lazy` also stands directly before it
- [ ] `__lazy_import__` - The built-in function behind the statement; it must reuse this word
- [ ] `async` - The other modifier keyword; use the same grammatical form where the language allows

**Consistency rule:**

The word chosen for `lazy` is reused inside `__lazy_import__`. It must not be spelled like any other keyword, builtin or exception name in the same language pack, because the pack maps each word back to exactly one Python term.

### Functional relationships

**This term works WITH:**

1. **`import`**: `lazy import module`

```python
lazy import json
```

2. **`from`**: `lazy from module import name`

```python
lazy from json import dumps
```

---

## Confidence Calibration

**Translation Difficulty: MEDIUM**

### Why MEDIUM for `lazy`

- The computing sense ("deferred") differs from the everyday sense ("unwilling to work")
- Some languages have an established term for lazy evaluation; many do not
- The word must be short and must not collide with another word in the pack

**For this term:** MEDIUM

**Rationale:** The concept is simple, but the choice between the everyday word and a "deferred" word depends on each language's computing usage.

**If your confidence doesn't match this assessment, FLAG FOR HUMAN REVIEW.**

---

## Translation Validation Checklist

**Before submitting your translation, verify:**

### 1. Concept Accuracy

- [ ] Means "deferred until needed", not "slow" and not an insult?
- [ ] Reads as a modifier of the import statement?

### 2. Linguistic Correctness

- [ ] Correct form for a modifier placed before the pack's `import` and `from` words?
- [ ] Lowercase where the script has case?

### 3. Consistency

- [ ] Reused unchanged inside `__lazy_import__`?
- [ ] Different from every other word in the language pack?

### 4. Usability

- [ ] One word, as short as reads naturally?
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
term: lazy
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

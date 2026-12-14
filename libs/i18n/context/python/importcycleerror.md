# Python Builtin: `ImportCycleError` - Translation Brief (Tier 1)

**Category:** builtin_type
**Type:** exception class
**Python Version:** 3.15+
**Difficulty:** MEDIUM

---

## Quick Summary

`ImportCycleError` is the exception Python raises when a lazy import produces a cycle: carrying out the deferred import leads, through other imports, back to that same import before it has finished. Added in Python 3.15 together with lazy imports, it is a subclass of `ImportError`, beside `ModuleNotFoundError`.

---

## Code Examples FIRST (Learn by Seeing)

### Example 1: Minimal Usage

```python
print(issubclass(ImportCycleError, ImportError))   # Output: True
```

**What this does:** `ImportCycleError` is a kind of `ImportError`. Code that already catches `ImportError` catches it too.

### Example 2: Common Pattern

```python
try:
    import reports
except ImportCycleError:
    print("A lazy import led back to itself")
except ModuleNotFoundError:
    print("The module is not installed")
except ImportError:
    print("Another import problem")
```

**What this does:** The three exceptions give three different answers to "why did the import fail?". The specific ones are listed before the general `ImportError`, which is also what most other circular imports raise.

### Example 3: Edge Case

```python
try:
    raise ImportCycleError("orders and invoices import each other", name="orders")
except ImportError as error:
    print(type(error).__name__)   # Output: ImportCycleError
    print(error.name)             # Output: orders
```

**What this shows:** The exception carries the attributes of `ImportError` (`name`, `path`, `msg`). Its type says that the problem is a cycle, not a missing module.

---

## Pattern Classification

**This term is:** EXCEPTION CLASS (Import Failure)

**Similar terms in this pattern:**

1. `ImportError` - The parent class: any failed import
2. `ModuleNotFoundError` - The sibling: the module does not exist
3. `RecursionError` - Another error about a process that leads back into itself

**Pattern rule:** An exception name is the pack's "error" element combined with a short description of the cause, built the way the pack builds its other import errors.

---

## Etymology (Brief)

**English Origin:** Compound (import + cycle + error)

**Root meaning:** "Import" is bringing a module into the program. "Cycle" is a closed loop, a path that returns to its start. "Error" marks the name as an exception.

**Why Python uses this:** "Circular import" and "import cycle" are the established names for modules that import each other. The exception names the cause directly.

---

## Concept Explanation (Intermediate Level)

**What it does:**

With lazy imports, the real work of an import starts at the first use of a name. That work can run other modules, and one of them can use the same lazy name again before the first import has finished. The import then depends on itself and cannot complete, and Python raises `ImportCycleError`. Its own description is one sentence: "Import produces a cycle."

The exception tells the programmer that the modules exist and are spelled correctly; the problem is their arrangement. The usual fix is to move the shared part into a third module. Circular imports that involve no lazy import still raise `ImportError` or `AttributeError`, as they did before Python 3.15.

**Key behaviors:**

1. **Subclass of `ImportError`:** Existing `except ImportError` handlers still catch it.

2. **About structure, not absence:** Raised when a lazy import leads back to itself. A missing module raises `ModuleNotFoundError`.

3. **Carries import details:** It has the `name`, `path` and `msg` attributes every `ImportError` has.

---

## Linguistic Form Recommendation

### Part of Speech

**In Python context:**

- **Grammatical role:** Compound noun (import + cycle + error)
- **Action vs State:** THING - names a kind of failure
- **Temporal aspect:** None

### Recommended Form

**Primary recommendation:** Follow the pattern of the pack's `ImportError` and `ModuleNotFoundError`: the same "error" element in the same position, the same "import" word, and the same joining convention and letter case. Where the two differ from each other, follow `ImportError`, the parent class, and flag the mismatch for review. Add one word for "cycle" or "loop" in the sense of a closed circle. Where the language has an established term for "circular import", use its word for "circular".

**Forms to AVOID:**

- ❌ A different word for "error" or for "import" than the pack's `ImportError`
- ❌ The pack's word for a `for` or `while` loop, where that word means repetition and not a closed circle
- ❌ A word for "bicycle", "period" or "season"; the sense is a circle that closes on itself
- ❌ A full sentence ("error because modules import each other")

---

## Ambiguity Resolution

**Does the English term have multiple meanings?**

YES (the word "cycle" has multiple meanings)

**If YES, identify the CORRECT meaning for Python:**

- ❌ Meaning 1: "One round of a repeating process" (a washing cycle, a clock cycle)
- ✅ Meaning 2: **A CLOSED LOOP OF DEPENDENCIES** (A needs B and B needs A)
- ❌ Meaning 3: "A bicycle"

**Example:**

English "cycle" can mean:

1. "The engine completes a cycle" (one round) ❌
2. "The two modules form an import cycle" (a circular dependency) ✅ **This is the Python meaning**
3. "She rides a cycle to work" (a bicycle) ❌

**Your translation should capture meaning #2: a circular dependency, the sense in "circular import" and "vicious circle".**

---

## Cross-References (Consistency Requirements)

### Terms that MUST align linguistically

**If translating `ImportCycleError`, check these translations:**

- [ ] `ImportError` - Must share the "import" word, the "error" element and its position
- [ ] `ModuleNotFoundError` - The sibling; same construction pattern
- [ ] `import` - The pack's import word, where the pack's `ImportError` is built from it
- [ ] `RecursionError` - Must not share a spelling; both describe self-reference

**Consistency rule:**

All three import exceptions should read as one family. The word must differ from every other word in the language pack.

### Functional relationships

**This term works WITH:**

1. **`ImportError`**: The parent class that also catches it

```python
try:
    import json
except ImportError:
    pass
```

2. **`lazy`**: The exception belongs to lazy imports, where a cycle surfaces at first use

```python
lazy import json
```

---

## Confidence Calibration

**Translation Difficulty: MEDIUM**

### Why MEDIUM for `ImportCycleError`

- Two of its three parts are already decided by the pack's `ImportError`
- The word for "cycle" must mean a closed circle, which is not always the first dictionary sense
- Three joined words can become long; the shortest natural form is preferred

**For this term:** MEDIUM

**Rationale:** The pattern is fixed by the existing import errors. The one new choice is the word for "cycle".

**If your confidence doesn't match this assessment, FLAG FOR HUMAN REVIEW.**

---

## Translation Validation Checklist

**Before submitting your translation, verify:**

### 1. Concept Accuracy

- [ ] Means an error caused by imports forming a circle?
- [ ] "Cycle" understood as circular dependency, not repetition or a bicycle?

### 2. Linguistic Correctness

- [ ] Correct compound form and word order for the target language?
- [ ] Same letter case convention as the pack's other exception names?

### 3. Consistency

- [ ] Same "error" element and position as the pack's `ImportError`?
- [ ] Same "import" word as the pack's `ImportError`?
- [ ] Different from every other word in the language pack?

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
term: ImportCycleError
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

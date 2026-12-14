# Python Builtin: `__lazy_import__` - Translation Brief (Tier 1)

**Category:** builtin
**Type:** function
**Python Version:** 3.15+
**Difficulty:** MEDIUM

---

## Quick Summary

`__lazy_import__()` is the low-level function behind the `lazy import` statement, as `__import__()` is the function behind `import`. It returns either the module or a placeholder that loads the module on first use. It is rarely called directly.

---

## Code Examples FIRST (Learn by Seeing)

### Example 1: Minimal Usage

```python
json = __lazy_import__("json")
print(json.dumps([1, 2]))   # Output: [1, 2]
```

**What this does:** The call takes a module name as text, like `__import__()`. The module is loaded when it is first needed.

### Example 2: Common Pattern

```python
# What most code writes (Python 3.15 and later):
#
#     lazy import json
#
# What that statement does behind the scenes:
json = __lazy_import__("json")
```

**What this does:** The statement form is the normal way to write a lazy import. The function is the hook that the statement calls. Like the statement, it works only in module-level code.

### Example 3: Edge Case

```python
name = "statistics"                  # the module name is only known at run time
module = __lazy_import__(name)
print(module.mean([1, 2, 3]))        # Output: 2
```

**What this shows:** Like `__import__()`, the function accepts a name computed while the program runs, which the statement form cannot do. Its other parameters (`globals`, `locals`, `fromlist`, `level`) match those of `__import__()`.

---

## Pattern Classification

**This term is:** SPECIAL BUILT-IN FUNCTION (double-underscore name)

**Similar terms in this pattern:**

1. `__import__` - The function behind `import`; the direct model for this name
2. `lazy` - The keyword whose statement this function implements
3. `import` - The statement family both belong to

**Pattern rule:** A double-underscore function name keeps its two leading and two trailing underscores. The words between them are the pack's `lazy` word and the word inside the pack's `__import__`.

---

## Etymology (Brief)

**English Origin:** Compound (lazy + import) between double underscores.

**Root meaning:** "Lazy" in computing means deferred until needed. "Import" means to bring a module into the program. The double underscores mark a name the language itself uses.

**Why Python uses this:** `__import__` already named the function behind `import`. The function behind `lazy import` takes the same shape with the keyword added in front.

---

## Concept Explanation (Intermediate Level)

**What it does:**

When Python runs `lazy import json`, it calls `__lazy_import__("json")` and binds the result to the name. Normally the result is a placeholder object, and the real import runs at the first use of the name. If lazy imports are switched off for that module, the function imports at once and returns the module itself.

Ordinary programs use the statement. The function can be called only from module-level code; inside a function or a class body it raises `SyntaxError`, as the statement does. Its main role is to be the one place a tool can replace to change how lazy imports behave.

**Key behaviors:**

1. **Mirrors `__import__`:** Same parameters, same role, with deferral added.

2. **May return a placeholder:** The result is either the module or a placeholder. Bound to a module-level name, the placeholder becomes the module on first use.

3. **Rarely called by hand:** It is the hook behind a statement, not an everyday function.

---

## Linguistic Form Recommendation

### Part of Speech

**In Python context:**

- **Grammatical role:** Function name built from a modifier and a noun or verb
- **Action vs State:** ACTION - performs a deferred import
- **Temporal aspect:** Deferred

### Recommended Form

**Primary recommendation:** Two underscores, then the pack's word for `lazy` joined to the word inside the pack's `__import__`, then two underscores. Use the joining order that reads naturally in the language (modifier before or after the head word) and the joining convention the pack uses inside other compounds.

**Forms to AVOID:**

- ❌ Dropping or changing the leading and trailing double underscores
- ❌ A different word for "import" than the one inside the pack's `__import__`
- ❌ A different word for "lazy" than the pack's `lazy` keyword
- ❌ The same spelling as the pack's `__import__`

---

## Ambiguity Resolution

**Does the English term have multiple meanings?**

NO

The name has one meaning: the function that performs a lazy import. Its two parts each have a decided word in the language pack (`lazy` and the word inside `__import__`), and this name combines them.

**Example:**

- ✅ `__lazy_import__("json")` returns the module, loaded on first use **This is the Python meaning**
- ❌ A general "load later" helper for data or files (it imports modules only)

---

## Cross-References (Consistency Requirements)

### Terms that MUST align linguistically

**If translating `__lazy_import__`, check these translations:**

- [ ] `__import__` - Must share the same "import" word and the same underscore shape
- [ ] `lazy` - Must reuse the same word
- [ ] `import` - The statement the pair of functions serves

**Consistency rule:**

`__lazy_import__` is to `__import__` as the statement `lazy import` is to `import`. A reader who knows the pack's `lazy` and `__import__` should be able to predict this name.

### Functional relationships

**This term works WITH:**

1. **`__import__`**: The non-deferred counterpart

```python
now = __import__("json")
later = __lazy_import__("json")
```

2. **`lazy` and `import`**: The statement form

```python
lazy import json
```

---

## Confidence Calibration

**Translation Difficulty: MEDIUM**

### Why MEDIUM for `__lazy_import__`

- The name is derived from two words the pack already has
- The joining order of modifier and head word differs between languages
- The underscores must be preserved exactly

**For this term:** MEDIUM

**Rationale:** Little is left to choose once `lazy` and `__import__` are decided. The care needed is in the derivation.

**If your confidence doesn't match this assessment, FLAG FOR HUMAN REVIEW.**

---

## Translation Validation Checklist

**Before submitting your translation, verify:**

### 1. Concept Accuracy

- [ ] Reads as "lazy import", the deferred form of `__import__`?

### 2. Linguistic Correctness

- [ ] Natural order of modifier and head word for the target language?

### 3. Consistency

- [ ] Same "import" word as inside the pack's `__import__`?
- [ ] Same word as the pack's `lazy`?
- [ ] Different from the pack's `__import__`?

### 4. Usability

- [ ] As short as the pack's own words allow?

### 5. Cultural Appropriateness

- [ ] No offensive meaning in the target culture?

### 6. Technical Compatibility

- [ ] Begins and ends with exactly two underscores?
- [ ] A valid Python identifier in the language's script?

---

## Translation Output Format

**Your translation:**

```yaml
term: __lazy_import__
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

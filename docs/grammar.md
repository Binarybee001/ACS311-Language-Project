# Grammar Reference

This document specifies the language accepted by the project's toolchain:

```
source text --lexer.py--> tokens --parser.py--> AST --interpreter.py--> execution
```

The language is a practical subset of Python 3, large enough to run class-based
programs such as `GrittBank.py`. The grammar below is written in EBNF and mirrors
the implementation: each rule corresponds to a method in `parser.py`, and each
lexical rule to a pattern in `lexer.py`.

## Notation

| Symbol          | Meaning                                      |
|-----------------|----------------------------------------------|
| `A B`           | `A` followed by `B`                          |
| `A \| B`        | `A` or `B`                                   |
| `[ A ]`         | zero or one `A`                              |
| `{ A }`         | zero or more `A`                             |
| `( A \| B )`    | grouping                                     |
| `"text"`        | literal keyword or operator token            |
| `UPPERCASE`     | a token type produced by the lexer           |
| `(* ... *)`     | comment                                      |

---

## 1. Lexical Grammar (`lexer.py`)

The lexer turns source text into a flat list of `Token(type, value, line, col)`.
The list always ends with `EOF`.

### 1.1 Token types

| Type      | Description                              | Examples                   |
|-----------|------------------------------------------|----------------------------|
| `NAME`    | identifier                               | `balance`, `Account`       |
| `KEYWORD` | reserved word                            | `def`, `if`, `None`        |
| `NUMBER`  | integer, float, hex/octal/binary literal | `0`, `3.14`, `0xFF`        |
| `STRING`  | string literal (raw source text kept)    | `"abc"`, `f"Hi {x}"`       |
| `OP`      | operator or punctuation                  | `+=`, `==`, `(`, `->`      |
| `NEWLINE` | end of a logical line                    |                            |
| `INDENT`  | indentation increased (block start)      |                            |
| `DEDENT`  | indentation decreased (block end)        |                            |
| `EOF`     | end of input                             |                            |

### 1.2 Identifiers and keywords

```ebnf
NAME      = ( letter | "_" ) { letter | digit | "_" } ;   (* Unicode-aware: [^\W\d]\w* *)
```

A word that appears in the keyword set is emitted as `KEYWORD`, otherwise `NAME`.

```
False   None    True    and     as      assert  async   await
break   class   continue def    del     elif    else    except
finally for     from    global  if      import  in      is
lambda  nonlocal not    or      pass    raise   return  try
while   with    yield
```

> `async`, `await` and `yield` are *lexed* as keywords, but the parser has no rule
> for them, so using them produces a syntax error (see [Section 5](#5-unsupported-features)).
> `match` is not a keyword and is treated as an ordinary `NAME`.

### 1.3 Numbers

```ebnf
NUMBER = "0" ( "x" | "X" ) hexdigit { hexdigit | "_" }
       | "0" ( "o" | "O" ) octdigit { octdigit | "_" }
       | "0" ( "b" | "B" ) bindigit { bindigit | "_" }
       | ( digits "." [ digits ] | "." digits | digits ) [ exponent ] ;

digits   = digit { digit | "_" } ;
exponent = ( "e" | "E" ) [ "+" | "-" ] digit { digit } ;
```

Underscores are allowed as digit separators. Complex (`1j`) and
suffixed literals are not supported.

### 1.4 Strings

```ebnf
STRING = [ prefix ] ( triple_dq | triple_sq | single_dq | single_sq ) ;

prefix    = any 0-2 letters from { r, b, u, f } (case-insensitive) ;
triple_dq = '"""' { any character } '"""' ;     (* may span lines *)
triple_sq = "'''" { any character } "'''" ;     (* may span lines *)
single_dq = '"'  { any char except '"'  newline or unescaped \ | escape } '"' ;
single_sq = "'"  { any char except "'"  newline or unescaped \ | escape } "'" ;
```

An unterminated single-line string raises `LexError: unterminated string literal`.

### 1.5 Operators and punctuation

Matched longest-first, so `**=` wins over `**`, which wins over `*`.

```
3 chars:  **=  //=  >>=  <<=  ...
2 chars:  ==  !=  <=  >=  +=  -=  *=  /=  %=  &=  |=  ^=
          //  **  ->  <<  >>  :=
1 char:   +  -  *  /  %  =  <  >  (  )  [  ]  {  }
          ,  :  .  ;  @  &  |  ^  ~
```

> `:=` (walrus) is lexed but never accepted by the parser.

### 1.6 Layout rules

The lexer implements Python's layout rules:

- **Indentation.** At the start of each logical line, leading whitespace is measured.
  A space counts as 1 column; a tab advances to the next multiple of 8.
  - Width greater than the top of the indent stack: push, emit `INDENT`.
  - Width smaller: pop and emit one `DEDENT` per level popped. If the width does not
    match an enclosing level: `LexError: unindent does not match any outer level`.
- **Blank and comment-only lines** produce no tokens.
- **Comments** run from `#` to end of line and are discarded.
- **Implicit line joining.** Inside `()`, `[]`, `{}` newlines are ignored (no `NEWLINE`,
  no indentation processing).
- **Explicit line joining.** A backslash immediately before a newline joins the next line.
- **End of input.** A final `NEWLINE` is added if missing, then one `DEDENT` for each open
  indentation level, then `EOF`.
- **Bracket errors.** An unmatched closer raises `unmatched ')'`; unclosed brackets at EOF
  raise `unclosed bracket at end of input`.
- Line endings `\r\n` and `\r` are normalised to `\n`.

---

## 2. Syntactic Grammar (`parser.py`)

The parser is a hand-written **recursive-descent** parser with one token of
look-ahead (plus a second token in two spots: keyword arguments and `not in`).

### 2.1 Program and blocks

```ebnf
file        = { statement } EOF ;

statement   = decorated
            | compound_stmt
            | simple_line ;

compound_stmt = funcdef | classdef | if_stmt | while_stmt
              | for_stmt | try_stmt | with_stmt ;

simple_line = simple_stmt { ";" simple_stmt } [ ";" ] NEWLINE ;

block       = ":" ( NEWLINE INDENT statement { statement } DEDENT
                  | simple_line ) ;                (* one-liner:  if x: return 1 *)
```

A single physical line may hold several simple statements separated by `;`.

### 2.2 Compound statements

```ebnf
decorated   = "@" test NEWLINE { "@" test NEWLINE } ( funcdef | classdef ) ;

funcdef     = "def" NAME "(" [ parameters ] ")" [ "->" test ] block ;

classdef    = "class" NAME [ "(" call_args ")" ] block ;

if_stmt     = "if" test block
              { "elif" test block }
              [ "else" block ] ;

while_stmt  = "while" test block [ "else" block ] ;

for_stmt    = "for" target_list "in" testlist block [ "else" block ] ;

try_stmt    = "try" block
              ( except_clause { except_clause } [ "else" block ] [ "finally" block ]
              | "finally" block ) ;

except_clause = "except" [ test [ "as" NAME ] ] block ;

with_stmt   = "with" with_item { "," with_item } block ;

with_item   = test [ "as" binary ] ;
```

`elif` is parsed as a nested `If` node inside `orelse`. A `try` with neither an `except`
nor a `finally` is rejected: `'try' needs an 'except' or 'finally' clause`.

### 2.3 Parameters

```ebnf
parameters  = parameter { "," parameter } [ "," ] ;

parameter   = "/"                                         (* positional-only marker *)
            | "*"                                         (* bare: keyword-only marker *)
            | [ "*" | "**" ] NAME [ ":" test ] [ "=" test ] ;
```

- Annotations (`: test`) are accepted in `def` parameter lists but **not** in `lambda`
  parameter lists (where `:` ends the list).
- `parameters` is used by `funcdef` (terminated by `)`) and `lambda` (terminated by `:`).

### 2.4 Simple statements

```ebnf
simple_stmt = "pass" | "break" | "continue"
            | return_stmt | import_stmt | from_stmt
            | raise_stmt | assert_stmt | global_stmt | nonlocal_stmt
            | del_stmt | expr_stmt ;

return_stmt   = "return" [ testlist ] ;
raise_stmt    = "raise" [ test [ "from" test ] ] ;
assert_stmt   = "assert" test [ "," test ] ;
global_stmt   = "global"   NAME { "," NAME } ;
nonlocal_stmt = "nonlocal" NAME { "," NAME } ;
del_stmt      = "del" testlist ;

import_stmt  = "import" alias_dotted { "," alias_dotted } ;
alias_dotted  = dotted_name [ "as" NAME ] ;
dotted_name   = NAME { "." NAME } ;

from_stmt     = "from" { "." | "..." } [ dotted_name ] "import"
                ( "*"
                | "(" alias { "," alias } [ "," ] ")"
                | alias { "," alias } ) ;
alias         = NAME [ "as" NAME ] ;

expr_stmt     = testlist
                [ "=" testlist { "=" testlist }          (* (chained) assignment *)
                | aug_op testlist                        (* augmented assignment *)
                | ":" test [ "=" test ] ] ;              (* annotated assignment *)

aug_op        = "+=" | "-=" | "*=" | "/=" | "//=" | "%="
              | "**=" | "&=" | "|=" | "^=" | ">>=" | "<<=" ;
```

An `expr_stmt` with none of the optional tails is an expression statement (`Expr` node).
The *left-hand sides* of assignments are parsed as ordinary expressions and are checked
for validity by the interpreter (`store`): names, attributes, subscripts, and
tuples/lists/starred forms thereof.

### 2.5 Expressions

Listed from **lowest** to **highest** precedence.

```ebnf
testlist    = star_expr { "," [ star_expr ] } ;        (* a Tuple if any comma *)

star_expr   = "*" binary
            | test ;

test        = lambda_expr
            | or_test [ "if" or_test "else" test ] ;   (* conditional expression *)

lambda_expr = "lambda" [ parameters ] ":" test ;

or_test     = and_test  { "or"  and_test } ;
and_test    = not_test  { "and" not_test } ;
not_test    = "not" not_test
            | comparison ;

comparison  = binary { comp_op binary } ;
comp_op     = "<" | ">" | "==" | ">=" | "<=" | "!="
            | "in" | "not" "in" | "is" | "is" "not" ;
```

Comparisons chain (`a < b <= c`) and are evaluated with short-circuiting.

```ebnf
binary(0)   = binary(1) { "|"  binary(1) } ;
binary(1)   = binary(2) { "^"  binary(2) } ;
binary(2)   = binary(3) { "&"  binary(3) } ;
binary(3)   = binary(4) { ( "<<" | ">>" ) binary(4) } ;
binary(4)   = binary(5) { ( "+" | "-" ) binary(5) } ;
binary(5)   = factor    { ( "*" | "/" | "//" | "%" | "@" ) factor } ;

factor      = ( "-" | "+" | "~" ) factor
            | atom_expr [ "**" factor ] ;               (* right-associative *)

atom_expr   = atom { call | subscript_op | attribute } ;
call        = "(" call_args ")" ;
subscript_op= "[" subscript "]" ;
attribute   = "." NAME ;
```

`binary` is the rule referred to elsewhere as `binary` (that is, `binary(0)`).
All binary operators are **left-associative** except `**`.

#### Call arguments

```ebnf
call_args   = [ argument { "," argument } [ "," ] ] ;

argument    = "*"  test                                 (* *args *)
            | "**" test                                 (* **kwargs *)
            | NAME "=" test                             (* keyword argument *)
            | test [ comp_for ] ;                       (* positional / generator arg *)
```

`call_args` is also used for class bases: `class A(Base, metaclass=Meta):`.

#### Subscripts and slices

```ebnf
subscript   = sub_item { "," [ sub_item ] } ;           (* a Tuple if any comma *)
sub_item    = [ test ] [ ":" [ test ] [ ":" [ test ] ] ] ;   (* x[i]  x[a:b]  x[a:b:c]  x[::2] *)
```

#### Comprehension clauses

```ebnf
comp_for    = comp_clause { comp_clause } ;
comp_clause = "for" target_list "in" or_test { "if" or_test } ;
target_list = binary { "," binary } [ "," ] ;           (* stops before "in" *)
```

`target_list` is also the target of a `for` statement. It uses `binary` (not `test`)
so that the `in` keyword is not consumed as a comparison operator.

### 2.6 Atoms

```ebnf
atom        = NAME
            | NUMBER
            | strings
            | "True" | "False" | "None"
            | "..."
            | paren_atom | list_atom | brace_atom ;

paren_atom  = "(" ")"                                              (* empty tuple *)
            | "(" star_expr comp_for ")"                           (* generator expression *)
            | "(" star_expr "," [ star_expr { "," [ star_expr ] } ] ")"   (* tuple *)
            | "(" star_expr ")" ;                                  (* grouping *)

list_atom   = "[" "]"
            | "[" star_expr comp_for "]"                           (* list comprehension *)
            | "[" star_expr { "," star_expr } [ "," ] "]" ;        (* list display *)

brace_atom  = "{" "}"                                              (* empty dict *)
            | "{" test ":" test comp_for "}"                       (* dict comprehension *)
            | "{" test ":" test { "," test ":" test } [ "," ] "}"  (* dict display *)
            | "{" test comp_for "}"                                (* set comprehension *)
            | "{" test { "," test } [ "," ] "}" ;                  (* set display *)

strings     = STRING { STRING } ;                                  (* implicit concatenation *)
```

Notes:
- `{}` is always an empty **dict**; there is no empty-set literal (use `set()`).
- Dict/set displays use `test`, so `*x` and `**d` unpacking inside `{...}` are not supported.
- Adjacent `STRING` tokens are concatenated at parse time. If any piece has an `f` prefix
  the result is a `JoinedStr`; otherwise it is a single `Constant`.

### 2.7 f-strings

An f-string body is split into literal text and replacement fields by
`parse_fstring`:

```ebnf
fstring_body = { literal_char | "{{" | "}}" | replacement } ;
replacement  = "{" expression [ "!" ( "r" | "s" | "a" ) ] [ ":" format_spec ] "}" ;
```

- `{{` and `}}` produce literal `{` and `}`.
- The expression is re-tokenised and parsed with `testlist`, wrapped in parentheses
  (so `{a, b}` yields a tuple).
- Brackets and nested quotes inside the expression are balanced when searching for the
  closing `}`. A `!` followed by `=` (as in `!=`) is not treated as a conversion.
- The format spec is stored as raw text. The **interpreter** expands nested fields in it
  at run time (`f"{x:{width}}"`) before calling `format()`.
- With an `r` prefix the literal text is kept verbatim; otherwise backslash escapes in it
  are decoded.
- Not supported: the self-documenting `{x=}` form.

---

## 3. Operator Precedence

From lowest (binds loosest) to highest (binds tightest):

| Level | Operators                                                    | Assoc. |
|-------|--------------------------------------------------------------|--------|
| 1     | `lambda`                                                     |        |
| 2     | `x if c else y`                                              | right  |
| 3     | `or`                                                         | left   |
| 4     | `and`                                                        | left   |
| 5     | `not x`                                                      | prefix |
| 6     | `in`, `not in`, `is`, `is not`, `<`, `<=`, `>`, `>=`, `!=`, `==` | chain |
| 7     | `\|`                                                         | left   |
| 8     | `^`                                                          | left   |
| 9     | `&`                                                          | left   |
| 10    | `<<`, `>>`                                                   | left   |
| 11    | `+`, `-`                                                     | left   |
| 12    | `*`, `/`, `//`, `%`, `@`                                     | left   |
| 13    | unary `+x`, `-x`, `~x`                                       | prefix |
| 14    | `**`                                                         | right  |
| 15    | call `f()`, subscript `x[i]`, attribute `x.a`                | left   |
| 16    | atoms: names, literals, `(...)`, `[...]`, `{...}`            |        |

Because `factor` parses `atom_expr ["**" factor]`, `-x ** 2` is `-(x ** 2)` and
`2 ** -1` is valid, exactly as in Python.

---

## 4. AST Node Reference

Every node is a `Node(kind, line, **fields)`. Statements are executed by
`Interpreter.exec_<Kind>`, expressions evaluated by `Interpreter.eval_<Kind>`.

### Statements

| Node            | Fields                                                    |
|-----------------|-----------------------------------------------------------|
| `Module`        | `body`                                                    |
| `FunctionDef`   | `name`, `params`, `returns`, `body`, `decorators`         |
| `ClassDef`      | `name`, `bases`, `keywords`, `body`, `decorators`         |
| `If`            | `test`, `body`, `orelse`                                  |
| `While`         | `test`, `body`, `orelse`                                  |
| `For`           | `target`, `iter`, `body`, `orelse`                        |
| `Try`           | `body`, `handlers`, `orelse`, `finalbody`                 |
| `ExceptHandler` | `exc_type`, `name`, `body`                                |
| `With`          | `items`, `body`                                           |
| `WithItem`      | `context`, `var`                                          |
| `Return`        | `value`                                                   |
| `Raise`         | `exc`, `cause`                                            |
| `Assert`        | `test`, `msg`                                             |
| `Assign`        | `targets`, `value`                                        |
| `AugAssign`     | `target`, `op`, `value`                                   |
| `AnnAssign`     | `target`, `annotation`, `value`                           |
| `Delete`        | `target`                                                  |
| `Global`, `Nonlocal` | `names`                                              |
| `Import`        | `names` (list of `Alias`)                                 |
| `ImportFrom`    | `module`, `level`, `names`                                |
| `Alias`         | `name`, `asname`                                          |
| `Pass`, `Break`, `Continue` | (none)                                        |
| `Expr`          | `value`                                                   |

### Expressions

| Node            | Fields                                                    |
|-----------------|-----------------------------------------------------------|
| `Constant`      | `value`                                                   |
| `Name`          | `id`                                                      |
| `JoinedStr`     | `values` (list of `Constant` / `FormattedValue`)          |
| `FormattedValue`| `value`, `format_spec`                                    |
| `BinOp`         | `op`, `left`, `right`                                     |
| `UnaryOp`       | `op`, `operand`                                           |
| `BoolOp`        | `op` (`and`/`or`), `values`                               |
| `Compare`       | `left`, `ops`, `comparators`                              |
| `IfExp`         | `test`, `body`, `orelse`                                  |
| `Lambda`        | `params`, `body`                                          |
| `Call`          | `func`, `args`, `keywords`                                |
| `Keyword`       | `name` (`None` for `**`), `value`                         |
| `Starred`       | `value`                                                   |
| `Attribute`     | `value`, `attr`                                           |
| `Subscript`     | `value`, `index`                                          |
| `Slice`         | `lower`, `upper`, `step`                                  |
| `Tuple`, `List`, `Set` | `elts`                                             |
| `Dict`          | `keys`, `values`                                          |
| `ListComp`, `SetComp`, `GeneratorExp` | `elt`, `generators`                 |
| `DictComp`      | `key`, `value`, `generators`                              |
| `Comprehension` | `target`, `iter`, `ifs`                                   |
| `Param`         | `name` (prefixed `*` / `**` where applicable), `annotation`, `default` |

---

## 5. Unsupported Features

The following Python features are **not** accepted. Most are rejected by the parser
(with a `Syntax error at line N, column M` message); a few are lexed but have no grammar rule.

| Feature                                  | Behaviour                                        |
|------------------------------------------|--------------------------------------------------|
| `async` / `await`                        | lexed as keywords; parser rejects                |
| `yield`, generator functions             | lexed as keyword; parser rejects                 |
| `match` / `case`                         | `match` is a plain `NAME`; statement not parsed  |
| Walrus `:=`                              | lexed as `OP`; parser rejects                    |
| Parenthesised `with (a as b, c as d):`   | not supported                                    |
| `{*a, *b}` / `{**d}` unpacking in braces | not supported                                    |
| f-string `{x=}`                          | not supported                                    |
| Relative imports (`from . import x`)     | parsed, but the interpreter raises `ImportError` |
| Complex number literals, `print >>`      | not supported                                    |
| Semicolons after a compound-statement header on the same line as the next compound statement | not applicable (standard Python rules) |

At run time the interpreter additionally hides `eval`, `exec`, `compile`, `globals`,
`locals`, `vars`, `__import__` and `breakpoint`.

---

## 6. Worked Example

Source (from `GrittBank.py`):

```python
def deposit(self, amount):
    if amount <= 0:
        return False
    self.balance += amount
    return True
```

Token stream (abridged):

```
KEYWORD def   NAME deposit   OP (   NAME self   OP ,   NAME amount   OP )   OP :   NEWLINE
INDENT
  KEYWORD if   NAME amount   OP <=   NUMBER 0   OP :   NEWLINE
  INDENT
    KEYWORD return   KEYWORD False   NEWLINE
  DEDENT
  NAME self   OP .   NAME balance   OP +=   NAME amount   NEWLINE
  KEYWORD return   KEYWORD True   NEWLINE
DEDENT
EOF
```

Derivation sketch:

```
file
 └─ statement → compound_stmt → funcdef
     ├─ "def" NAME("deposit") "(" parameters ")"
     └─ block
         ├─ statement → if_stmt
         │    ├─ test → comparison:  amount <= 0
         │    └─ block → simple_line → return_stmt → False
         ├─ statement → simple_line → expr_stmt → self.balance += amount
         └─ statement → simple_line → return_stmt → True
```

Resulting AST (`python parser.py GrittBank.py --ast`, abridged):

```
FunctionDef name='deposit'
  params:
    Param name='self'
    Param name='amount'
  body:
    If
      test:
        Compare ops: ['<=']
      body:
        Return
          Constant value=False
    AugAssign op='+='
      target: Attribute attr='balance'
      value:  Name id='amount'
    Return
      Constant value=True
```

---

## 7. Running the Tools

```
python lexer.py GrittBank.py                 # print token table + token counts
python parser.py GrittBank.py                # summary report (classes, functions, stats)
python parser.py GrittBank.py --tokens       # token stream
python parser.py GrittBank.py --ast          # full AST dump
python interpreter.py GrittBank.py           # execute the program
python interpreter.py script.py a b c        # extra args become sys.argv[1:]
```

### Error types

| Error        | Raised by     | Example message                                                    |
|--------------|---------------|--------------------------------------------------------------------|
| `LexError`   | `lexer.py`    | `Lexical error at line 4, column 9: unexpected character '$'`      |
| `ParseError` | `parser.py`   | `Syntax error at line 7, column 1: expected ':' but found NEWLINE` |
| Runtime      | `interpreter.py` | Real Python exceptions, reported with a mini traceback          |

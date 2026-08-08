# 受限数学语言与 Lean 编译规范

## 1. 规范地位与边界

本文定义阶段五必须实现的 `math-ir-v2`。它是
[形式化覆盖层与数据契约](02-形式化覆盖层与数据契约.md)、
[改造方案与模块职责](03-改造方案与模块职责.md)和
[实施顺序与验收标准](04-实施顺序与验收标准.md)的规范性补充；三者涉及数学 IR、类型检查和 Lean 编译时，以本文为准。

`FormalIRParser` 和 `LeanCompiler` 仍支持旧的 `logic-ir-v1` 命题骨架，但该路径只把公式 ID 当作不可解释的 `Prop`，结果固定标记为 `propositional-only`。`LeanCompiler` 对经过确认和机械检查的 `math-ir-v2` 走独立的数学发射路径；只有该路径的任务才可以标记为 `mathematical`。旧 IR 不得显示为数学命题已证明。

系统明确禁止直接建立

\[
\text{任意 LaTeX 字符串}\longrightarrow\text{Lean 源码}
\]

的通道。允许且要求实现的通道是

\[
\text{原文公式}
\longrightarrow
\text{AI 数学解释候选}
\longrightarrow
\text{math-ir-v2}
\longrightarrow
\text{结构、类型、定义域和量纲检查}
\longrightarrow
\text{人工确认}
\longrightarrow
\text{Lean 定理声明}.
\]

原始 `latex_raw` 在该流程中始终只是只读来源。受限 LaTeX 解析器可以帮助产生或检查候选，但不能绕过 AI 语义审核，也不能直接生成可运行的 Lean。

## 2. 两层中间表示

系统必须区分以下两层，不能继续共用含义不清的 `formal_ir` 字符串。

### 2.1 数学表达式层 `MathExprIR`

这一层表示变量、常数、函数和数学运算的内部结构。例如

\[
\frac{x^2-1}{x}=x-\frac1x
\]

必须表示为由 `eq`、`div`、`sub`、`pow_nat`、`var` 和 `int` 组成的树，而不是字符串，也不是 `EQ-0001` 这样的公式 ID。

### 2.2 命题逻辑层 `FormulaIR`

这一层组合已经有数学含义的谓词：

\[
\neg P,\quad P\land Q,\quad P\lor Q,\quad P\rightarrow Q,\quad P\leftrightarrow Q,
\]

以及全称量词和存在量词。逻辑叶节点必须是类型正确的数学谓词或对已登记谓词的引用，不能是未经解释的任意文本。

逻辑块类型决定如何从若干 `FormulaIR` 生成证明任务；数学表达式层决定每个叶节点究竟在证明什么。这两个职责必须分离。

## 3. 数据模型

### 3.1 版本字段

每个 `FormalizationCandidateSet` 和 `ConfirmedFormalization` 根对象必须包含：

```text
ir_version = "math-ir-v2"
```

聚合内的 `MathExprIR` 和 `FormulaIR` 继承根版本；单独序列化或通过 API 传输一个 IR 时也必须携带该版本。解析器只接受显式支持的版本。没有版本、版本未知或混用不同版本时必须拒绝，不能猜测。

### 3.2 符号声明 `SymbolDeclarationIR`

权威语义字段为：

```text
symbol_id
formal_name
type_ir
quantifier
scope_logic_block_id
dimension_ir | null
source_object_ids[]
```

`formal_name` 只允许 ASCII 字母开头，后接 ASCII 字母、数字或下划线；Lean 名称由 `symbol_id` 确定性消毒后生成，不能把用户字符串直接拼入源码。

`type_ir` 使用封闭结构：

```text
{"type": "Nat"}
{"type": "Int"}
{"type": "Rat"}
{"type": "Real"}
{"type": "Complex"}
{"type": "Function", "arguments": [TYPE...], "result": TYPE}
```

首个可验收版本必须支持 `Nat`、`Int`、`Rat`、`Real` 以及一元实函数 `Real -> Real`。`Complex` 和多元函数可以保留在契约中，但在编译器实现前必须返回 `MATH_IR_UNSUPPORTED_TYPE`，不能退化为 `Real`。

### 3.3 量纲 `DimensionIR`

标量量纲表示为基本量纲到整数指数的规范映射：

```json
{"L": 1, "T": -1}
```

表示速度的量纲

\[
[v]=L^1T^{-1}.
\]

缺少 `dimension_ir` 表示量纲未知，不表示无量纲。无量纲必须显式表示为空映射 `{}`。

函数量纲分别登记参数量纲和结果量纲：

```json
{
  "arguments": [{"L": 1}],
  "result": {"L": 1, "T": -1}
}
```

例如该对象表示函数输入是长度，输出是速度。函数应用的量纲等于结果量纲；对一元函数求导时，导数量纲为

\[
[f'(x)]=[f(x)]-[x].
\]

对乘除法和整数次幂，程序计算：

\[
[ab]=[a]+[b],\qquad
\left[\frac{a}{b}\right]=[a]-[b],\qquad
[a^n]=n[a].
\]

加法、减法、等式和大小比较要求两侧量纲相同：

\[
[a+b]\text{ 有定义}\Longleftrightarrow[a]=[b].
\]

量纲检查结果单独保存为机械证据。首个版本在量纲检查通过后把带量纲实数量映射为 Lean 的 `Real`；这只证明数值关系，不声称 Lean 已证明单位换算。若以后在 Lean 中引入带量纲类型，必须升级 IR 和工具链版本，不能静默改变现有语义。

量纲相同不表示数值单位相同。例如米和厘米都具有量纲 $L$，但

\[
1\ \mathrm{m}=100\ \mathrm{cm}.
\]

因此进入 Lean 前，所有带单位数值必须归一到该量纲的项目固定规范单位。单位适配器只根据已确认单位产生精确有理比例和 `UnitNormalizationEvidence`；规范化器把比例显式写成 `rat` 与 `mul` 节点。比例未知、只能浮点近似或单位未确认时返回 `MATH_IR_UNIT_NORMALIZATION_REQUIRED`。编译器不能仅因量纲相同就把不同单位的数值直接比较。

### 3.4 数学表达式 `MathExprIR`

允许的核心节点如下。所有节点都必须使用对象形式，不能用字符串代替子表达式。

```text
var(symbol_ref)
int(value)
rat(numerator, denominator)
cast(operand, target_type)
neg(operand)
add(operands[])
sub(left, right)
mul(operands[])
div(numerator, denominator, division_semantics)
pow_nat(base, exponent)
abs(operand)
app(function, arguments[])
deriv(function, at)
```

JSON 编码统一使用必填判别字段 `node`。各节点除下表字段外不得出现其他字段：

| `node` | 必填字段 | 字段类型 |
|---|---|---|
| `var` | `symbol_ref` | 非空 ID 字符串 |
| `int` | `value` | JSON 整数 |
| `rat` | `numerator`, `denominator` | JSON 整数 |
| `cast` | `operand`, `target_type` | 表达式、`TypeIR` |
| `neg`, `abs` | `operand` | 表达式 |
| `add`, `mul` | `operands` | 至少两个表达式的数组 |
| `sub` | `left`, `right` | 表达式、表达式 |
| `div` | `numerator`, `denominator`, `division_semantics` | 表达式、表达式、封闭枚举 |
| `pow_nat` | `base`, `exponent` | 表达式、非负 JSON 整数 |
| `app` | `function`, `arguments` | 表达式、表达式数组 |
| `deriv` | `function`, `at` | 表达式、表达式 |

约束如下：

- `int.value`、`rat.numerator`、`rat.denominator` 和 `pow_nat.exponent` 使用 JSON 整数，不接受数字字符串；
- `rat.denominator` 必须严格大于零，并在规范化时约分；
- `cast` 只允许显式的数系扩张 `Nat -> Int -> Rat -> Real` 及其顺序组合，禁止反向或无关类型转换；
- `add` 和 `mul` 至少有两个操作数，规范化时保持原顺序，不用交换律擅自重排原文；
- `pow_nat.exponent` 必须满足 $n\geq0$；
- 核心版本的 `division_semantics` 只能是 `partial`；
- `div` 的操作数类型只允许 `Rat` 或 `Real`；`Nat` 和 `Int` 除法不属于本节点语义；
- 整数字面量根据父节点要求定型，例如 `x : Real` 时 `x + 1` 中的 `1` 直接是 `Real` 字面量，不构成从 `Int` 到 `Real` 的隐式转换；
- `app` 的参数个数和类型必须等于函数声明；
- `deriv` 要求函数类型为 `Real -> Real` 且求值点为 `Real`，结果为 `Real`。

普通物理和代数文档中的分式采用部分定义语义：

\[
\frac ab\text{ 有定义}\Longrightarrow b\ne0.
\]

程序必须为每个 `partial` 除法生成定义良好性义务 $b\ne0$。义务只能通过以下方式解除：非零数值常量可由程序直接判定；规范形式完全相同的已确认条件可直接引用。当前 `math-ir-v2` 实现对其余未解除义务记录机械诊断并拒绝候选进入确认/Lean 编译；它不会把义务静默改成新假设。后续若增加独立 `well-definedness` 任务，必须单独扩展任务契约和依赖证据。程序不能因为 Lean 规定 $0^{-1}=0$ 而静默删除原文数学中的非零条件，也不能未经人工确认就把新条件加入原文命题。

普通导数采用通常的部分定义语义。每个 `deriv(f, x)` 产生

\[
\operatorname{DifferentiableAt}_{\mathbb R}(f,x)
\]

义务。虽然 Lean 的 `deriv f x` 在不可导点也有一个约定值，编译器仍不得用这个约定值代替原文中的“导数存在”。完全相同的已确认 `differentiable_at` 条件可直接引用；否则候选保持不完整并在确认前被拒绝。当前实现不生成独立任务，也不能静默补充可导假设；若未来增加该任务，必须先扩展任务契约和依赖证据。

### 3.5 谓词与公式 `FormulaIR`

数学谓词节点为：

```text
eq(left, right)
ne(left, right)
lt(left, right)
le(left, right)
gt(left, right)
ge(left, right)
differentiable_at(function, at)
approx_abs(left, right, tolerance)
approx_rel(left, right, tolerance)
predicate_ref(expression_ref)
```

逻辑节点为：

```text
not(operand)
and(operands[])
or(operands[])
implies(premises[], conclusion)
iff(left, right)
forall(binders[], body)
exists(binders[], body)
false
```

谓词和逻辑节点的 JSON 字段固定如下：

| `node` | 必填字段 | 字段类型 |
|---|---|---|
| `eq`, `ne`, `lt`, `le`, `gt`, `ge` | `left`, `right` | 表达式、表达式 |
| `differentiable_at` | `function`, `at` | 表达式、表达式 |
| `approx_abs`, `approx_rel` | `left`, `right`, `tolerance` | 表达式、表达式、表达式 |
| `predicate_ref` | `expression_ref` | 非空 ID 字符串 |
| `not` | `operand` | 公式 |
| `and`, `or` | `operands` | 至少两个公式的数组 |
| `implies` | `premises`, `conclusion` | 非空公式数组、公式 |
| `iff` | `left`, `right` | 公式、公式 |
| `forall`, `exists` | `binders`, `body` | 非空 binder 数组、公式 |
| `false` | 无 | 不允许其他字段 |

`binder` 固定包含 `symbol_ref` 和与符号声明一致的 `quantifier`。规范 JSON 使用 UTF-8、对象键按字典序、无浮点数、无注释、无重复键。规范化器可以约分有理数、统一节点编码和删除机械派生字段，但不得利用交换律重排操作数，也不得做会改变来源对应关系的代数化简。

`eq` 和 `ne` 要求两侧类型相同；顺序比较首个版本只支持 `Nat`、`Int`、`Rat` 和 `Real`；所有逻辑操作数必须具有 `Prop` 类型。

`differentiable_at` 要求 `function : Real -> Real` 且 `at : Real`。`approx_abs` 和 `approx_rel` 是便于审核的规范表面节点，规范化器必须按第 5 节展开成 `abs`、`sub`、`div`、`le`、`and` 与相应定义良好性条件；Lean 发射器不直接处理未展开的近似节点。

量词的变量作用域只覆盖其 `body`。同一个 `symbol_id` 不得在相交作用域重复绑定；自由变量、作用域泄漏和捕获都必须在人工审核前拒绝。

### 3.6 数学表达式登记 `MathExpressionCandidate`

为避免同一原文公式在不同命题中被重复翻译成不同数学含义，候选集新增规范化登记：

```text
expression_id
source_formula_ids[]
source_object_ids[]
role                 term | predicate
math_ir
symbol_refs[]
inferred_type
inferred_dimension
ambiguities[]
```

`math_ir` 是唯一语义来源。`inferred_type` 和 `inferred_dimension` 由程序重建，AI 提交的同名字段只能作为诊断提示，不得成为权威数据。

`FormalPropositionCandidate.formal_ir` 只能由逻辑节点和 `predicate_ref` 组成。`assumption_refs`、`premise_formula_ids` 和 `conclusion_formula_ids` 继续用于来源展示和图派生，但验证器必须检查它们与 `formal_ir` 引用的表达式、条件完全一致。Lean 编译器只读取规范 IR，不能从公式 ID 的名称猜测数学内容。

分类分支的 `branch_cases` 是另一个封闭结构，不接受 Lean 字符串或自然语言结论。对上下文 \(\Gamma\)、条件 \(B_i\) 和结论 \(C_i\)，编译器生成的三个任务语义严格为

\[
\Gamma\to(B_1\lor\cdots\lor B_n),
\qquad
\Gamma\land B_i\to C_i,
\qquad
\Gamma\to\neg(B_i\land B_j).
\]

第二类任务在 Lean 声明中把 \(B_i\) 作为独立确认假设、把 \(C_i\) 作为目标，因此不会错误生成 \(\Gamma\to B_i\)。缺失结论映射时只保留第一类和第三类任务，并记录稳定诊断；程序不猜测 \(C_i\)。

## 4. 类型检查规则

设符号环境为

\[
\Gamma=\{x_1:\tau_1,\ldots,x_n:\tau_n\}.
\]

记

\[
\Gamma\vdash e:\tau
\]

表示在声明环境中表达式 $e$ 的类型为 $τ$。核心规则为：

\[
\frac{x:\tau\in\Gamma}{\Gamma\vdash x:\tau},
\]

\[
\frac{\Gamma\vdash a:\tau\quad\Gamma\vdash b:\tau}
{\Gamma\vdash a+b:\tau},
\qquad
\frac{\Gamma\vdash a:\tau\quad\Gamma\vdash b:\tau}
{\Gamma\vdash a=b:\mathrm{Prop}},
\]

\[
\frac{\Gamma\vdash a:\tau\quad\Gamma\vdash b:\tau\quad\tau\in\{\mathrm{Rat},\mathrm{Real}\}}
{\Gamma\vdash a/b:\tau}
\]

类型正确和定义良好必须分别检查。记 $O(e)$ 为表达式 $e$ 产生的定义良好性义务集合，则

\[
O(a/b)=O(a)\cup O(b)\cup\{b\ne0\},
\]

\[
O(\operatorname{deriv}(f,x))
=O(f)\cup O(x)\cup
\{\operatorname{DifferentiableAt}_{\mathbb R}(f,x)\}.
\]

因此 $a/b$ 即使操作数类型正确，也不代表它在原文语义下已经有定义。当前实现只有在每个 $q\in O(e)$ 都由确认条件直接提供时才允许表达式进入主数学任务；未解除义务会使候选保持不完整，而不是被编译器补成假设。

函数和导数规则为：

\[
\frac{\Gamma\vdash f:\tau_1\to\tau_2\quad\Gamma\vdash x:\tau_1}
{\Gamma\vdash f(x):\tau_2},
\]

\[
\frac{\Gamma\vdash f:\mathbb R\to\mathbb R\quad\Gamma\vdash x:\mathbb R}
{\Gamma\vdash \operatorname{deriv}(f,x):\mathbb R}.
\]

类型检查不得进行未经声明的强制转换。若要把变量或复合表达式从 `Nat`、`Int` 或 `Rat` 放入 `Real`，IR 必须使用 `cast` 节点；缺少该节点时返回 `MATH_IR_EXPLICIT_CAST_REQUIRED`。整数和有理数字面量由父节点的期望类型直接定型，不属于类型转换。

## 5. 近似语义

`≈` 不是一个可以直接映射到 Lean 的运算符。候选必须选择并显示以下一种明确定义。

绝对误差：

\[
\operatorname{approxAbs}(a,b,\varepsilon)
\quad\overset{\mathrm{def}}{\Longleftrightarrow}\quad
|a-b|\leq\varepsilon\land\varepsilon\geq0.
\]

相对误差：

\[
\operatorname{approxRel}(a,b,\varepsilon)
\quad\overset{\mathrm{def}}{\Longleftrightarrow}\quad
\frac{|a-b|}{|b|}\leq\varepsilon
\land\varepsilon\geq0
\land b\ne0.
\]

首个版本要求 `approx_abs` 和 `approx_rel` 的左右两项都是 `Real` 且量纲相同。绝对误差的 `tolerance` 也是 `Real`，量纲与左右两项相同；相对误差的 `tolerance` 是无量纲 `Real`。这些条件在展开前检查，不能依靠 Lean 自动补类型。

近似候选还必须说明误差是逐点成立、在给定区间内成立，还是仅在某个极限条件下成立。首个版本只编译逐点绝对误差和逐点相对误差；其余情况返回 `MATH_IR_UNSUPPORTED_APPROXIMATION_SCOPE`。

## 6. 受限 LaTeX 子集

### 6.1 用途

受限解析器的输出只能是 `MathExprIR` 候选或结构化错误。它不是主业务入口，也不能直接调用 Lean 编译器。

### 6.2 首个版本允许的记号

```text
已声明的单字符或命名符号
十进制整数
+  -  \cdot  \times
\frac{...}{...}
^{非负整数}
(...)  \left(...\right)
=  \ne  <  \le  >  \ge
\land  \lor  \neg  \to  \leftrightarrow
|...|  \lvert...\rvert
```

空白不影响语义。所有非空白字符必须被词法分析器完整消费；不能使用正则表达式只提取认识的片段并忽略剩余字符。

### 6.3 必须拒绝或交给 AI 解释的输入

首个版本必须拒绝：

- 未登记的 LaTeX 命令；
- 隐式乘法，如 `2x`、`xy` 和相邻括号；
- 依赖排版判断含义的上下标；
- 不在符号表中的多字符标识符；
- 积分、求和、极限、矩阵、分段函数和偏导记号；
- 把单位直接写进数字表达式；
- 宏定义、环境定义和任何可能插入 Lean 文本的转义内容。

这些限制不表示数学 IR 永远不能表达相应概念。例如普通一元导数由 AI 显式翻译为 `deriv` 节点并经人工确认；只是受限 LaTeX 解析器不猜测各种导数排版的含义。

### 6.4 失败原则

解析函数是部分函数：

\[
P:\mathcal L_{\mathrm{subset}}\rightharpoonup\mathrm{MathExprIR}.
\]

只有输入属于规定子集时 (P) 才有结果。未知、歧义或残留字符必须返回错误；绝不允许产生“尽量猜测”的 IR。

## 7. 示例：有理恒等式

原文为

\[
x\ne0,\qquad \frac{x^2-1}{x}=x-\frac1x.
\]

确认后的语义对象必须等价于：

```json
{
  "ir_version": "math-ir-v2",
  "binders": [{"symbol_ref": "SYM-x", "quantifier": "forall"}],
  "hypotheses": [
    {"node": "predicate_ref", "expression_ref": "EXPR-x-ne-zero"}
  ],
  "goal": {"node": "predicate_ref", "expression_ref": "EXPR-rational-identity"}
}
```

其中 `SYM-x.type_ir = {"type": "Real"}`，两个表达式登记分别是：

```json
{"node":"ne","left":{"node":"var","symbol_ref":"SYM-x"},"right":{"node":"int","value":0}}
```

和

```json
{
  "node": "eq",
  "left": {
    "node": "div",
    "division_semantics": "partial",
    "numerator": {
      "node": "sub",
      "left": {"node": "pow_nat", "base": {"node": "var", "symbol_ref": "SYM-x"}, "exponent": 2},
      "right": {"node": "int", "value": 1}
    },
    "denominator": {"node": "var", "symbol_ref": "SYM-x"}
  },
  "right": {
    "node": "sub",
    "left": {"node": "var", "symbol_ref": "SYM-x"},
    "right": {
      "node": "div",
      "division_semantics": "partial",
      "numerator": {"node": "int", "value": 1},
      "denominator": {"node": "var", "symbol_ref": "SYM-x"}
    }
  }
}
```

两个除法节点都产生同一个规范义务 $x\ne0$，验证器将它们去重并连接到已确认条件 `EXPR-x-ne-zero`。

组装后的 Lean 源码示例为：

```lean
theorem rational_identity (x : Real) (hx : x ≠ 0) :
    (x ^ 2 - 1) / x = x - 1 / x := by
  field_simp [hx] <;> ring
```

生成器固定输出 Lean 的 `≠`，并纳入黄金测试。定理成立的代数理由是

\[
\begin{aligned}
\frac{x^2-1}{x}
&=\frac{x^2}{x}-\frac1x\\
&=x^2x^{-1}-x^{-1}\\
&=x(xx^{-1})-x^{-1}\\
&=x-\frac1x,
\end{aligned}
\]

其中 $xx^{-1}=1$ 使用了 $x\ne0$。

## 8. Lean 映射

### 8.1 类型和表达式

固定映射如下：

```text
Nat                    -> Nat
Int                    -> Int
Rat                    -> Rat
Real                   -> Real
Function([A], B)       -> A -> B
int(n)                 -> n（由父节点期望类型定型；无期望类型时保留为 `Int`）
rat(p, q)              -> ((p : T) / (q : T))
cast(a, T)             -> (a : T)
add                    -> +
sub                    -> -
mul                    -> *
div                    -> /
pow_nat                -> ^
abs                    -> abs
app(f, [x])            -> f x
deriv(f, x)            -> deriv f x
```

谓词和逻辑映射如下：

```text
eq  ne  lt  le  gt  ge -> =  ≠  <  ≤  >  ≥
differentiable_at      -> DifferentiableAt ℝ f x
not                    -> ¬
and                    -> ∧
or                     -> ∨
implies                -> →
iff                    -> ↔
forall                 -> ∀
exists                 -> ∃
false                  -> False
```

实现可输出相应 Unicode Lean 符号，但同一工具链版本内必须逐字节稳定。发射器必须按节点递归生成并显式加括号，不能依赖字符串替换或正则表达式猜测优先级。

### 8.2 定理声明与证明策略分离

`ProofTask` 至少分开保存：

```text
theorem_declaration
theorem_declaration_sha256
proof_strategy_ir | null
proof_strategy_source | null
generated_source | null
generated_source_sha256 | null
```

只有存在有效策略时才组装：

\[
\text{generated_source}
=
\text{fixed_imports}
+\text{theorem_declaration}
+\text{proof_strategy_source}.
\]

AI 或策略搜索器只能提交受约束的 `proof_strategy_ir` 候选。首个版本使用封闭策略节点，例如 `aesop`、`ring`、`norm_num`、`linarith` 以及参数只能引用确认假设的 `field_simp`；`proof_strategy_source` 由程序从策略 IR 产生，不接受任意 Lean 文本。组装前程序重新计算声明哈希，并把策略固定放入声明的 `by` 块。没有策略时任务保持 `awaiting-strategy`，不得用 `sorry`、`admit` 或虚假 `True` 生成可运行源码。

当前仓库的首个实现对已支持的数学任务只选择固定策略，因此生成的 `ProofTask` 总是包含非空源码；未选择策略的扩展任务必须在契约升级后使用上述 `awaiting-strategy` 状态，不能把空值伪装成可运行源码。

纯命题逻辑任务可以使用固定 `aesop` 模板。多项式、有理式、线性算术和导数任务分别使用独立策略类别；策略失败只表示未找到证明，不允许回退成把整个数学谓词声明为 `Prop`。

### 8.3 确定性要求

相同 `ConfirmedFormalization`、IR 版本、编译器版本和工具链规范必须产生逐字节相同的：

- Lean 名称；
- import 列表及顺序；
- binder 顺序；
- 定理声明；
- 定义良好性义务顺序；
- 任务 ID、声明哈希和源码哈希。

编译输出不得包含当前时间、随机数、数据库自增 ID、绝对文件路径或依赖遍历偶然顺序。

## 9. 编译前验证和错误码

验证按固定顺序执行：

1. IR 版本和 JSON 结构；
2. ID、来源和作用域；
3. 符号绑定；
4. 类型推导；
5. 量纲推导；
6. 定义良好性义务；
7. 逻辑块模板完整性；
8. Lean 后端支持范围。

至少定义以下稳定错误码：

```text
MATH_IR_VERSION_REQUIRED
MATH_IR_UNSUPPORTED_VERSION
MATH_IR_UNKNOWN_NODE
MATH_IR_UNKNOWN_FIELD
MATH_IR_UNKNOWN_REFERENCE
MATH_IR_UNDECLARED_SYMBOL
MATH_IR_SCOPE_VIOLATION
MATH_IR_TYPE_MISMATCH
MATH_IR_EXPLICIT_CAST_REQUIRED
MATH_IR_DIMENSION_UNKNOWN
MATH_IR_DIMENSION_MISMATCH
MATH_IR_UNIT_NORMALIZATION_REQUIRED
MATH_IR_DIVISION_DOMAIN_UNDISCHARGED
MATH_IR_INVALID_RATIONAL
MATH_IR_INVALID_POWER
MATH_IR_FUNCTION_ARITY_MISMATCH
MATH_IR_DERIVATIVE_TYPE_MISMATCH
MATH_IR_DIFFERENTIABILITY_UNDISCHARGED
MATH_IR_UNSUPPORTED_TYPE
MATH_IR_UNSUPPORTED_NODE
MATH_IR_UNSUPPORTED_APPROXIMATION_SCOPE
LATEX_SUBSET_UNKNOWN_COMMAND
LATEX_SUBSET_AMBIGUOUS_JUXTAPOSITION
LATEX_SUBSET_UNCONSUMED_INPUT
LEAN_EMIT_UNSAFE_IDENTIFIER
```

错误对象必须包含 IR 路径、稳定错误码、简短说明和相关来源 ID。错误不能只存在于 Lean 编译日志中。

## 10. 代码模块与调用边界

目标模块为：

```text
contracts/math_ir.py
    提供版本化传输模型、类型/量纲/binder/策略的封闭边界模型；表达式节点由领域规范化器按 `node` 判别

domain/math_ir_normalizer.py
    规范化 JSON（`normalize_math_ir`）；不读数据库，不调用 Lean

domain/math_ir_type_checker.py
    根据确认符号环境推导类型（`type_check`）

domain/dimension_checker.py
    推导量纲并产生机械诊断（`check_dimensions`）

domain/well_definedness.py
    生成除法等定义良好性义务并匹配确认条件

domain/proof_task_templates.py
    把逻辑块类型展开为覆盖、分支、反证等任务

adapters/restricted_latex/
    可选的受限 LaTeX 候选解析器；无权调用 Lean

adapters/lean_review/declaration_emitter.py
    只把已检查的 IR 发射为 Lean 定理声明

adapters/lean_review/strategy_assembler.py
    将不可变声明与证明策略安全组装

adapters/lean_review/task_runner.py
    只运行已生成且声明/源码哈希匹配的源码
```

### 10.1 领域对象和接口

`contracts/math_ir.py` 使用以 `node` 为判别字段的封闭联合类型。所有模型设置 `extra = forbid`，确认对象不可变；语义字段不得使用 `dict[str, Any]` 或任意表达式字符串逃避结构校验。

领域接口固定为等价于以下签名的纯函数或无状态服务：

```python
normalize_math_ir(ir, ir_version) -> NormalizedMathIR

type_check(
    ir: NormalizedMathIR,
    symbols: SymbolEnvironment,
) -> TypedMathIR

check_dimensions(
    ir: TypedMathIR,
    units: ConfirmedUnitEnvironment,
) -> DimensionCheckedMathIR

collect_well_definedness(
    ir: DimensionCheckedMathIR,
    confirmed_conditions: list[FormulaIR],
) -> list[WellDefinednessObligation]

compile_task_specs(
    block: ConfirmedLogicBlock,
    proposition: CheckedFormulaIR,
    obligations: list[WellDefinednessObligation],
) -> list[ProofTaskSpec]

emit_declaration(task: ProofTaskSpec) -> LeanDeclaration

emit_strategy(strategy: ProofStrategyIR, task: ProofTaskSpec) -> LeanStrategySource

assemble_source(
    declaration: LeanDeclaration,
    strategy: LeanStrategySource,
    toolchain: ToolchainSpec,
) -> GeneratedLeanSource
```

每个返回对象携带规范输入哈希和编译器版本。任何函数失败都返回或抛出包含稳定错误码与 IR 路径的领域诊断；不得返回部分 Lean 字符串让后续步骤继续猜测。

### 10.2 应用层编排

`ValidateCandidates` 调用规范化、类型、量纲和定义良好性分析，只保存机械结果，不生成 Lean。`ConfirmFormalization` 只接收验证通过且人工决定完整的候选。`CompileProofTasks` 先生成 `ProofTaskSpec` 和声明，再处理可选策略。`RunProofTasks` 只接受声明哈希、完整源码哈希和当前确认版本全部匹配的任务。

声明发射器和策略发射器必须可分别做黄金测试。数据库、Web、AI 和 Lean 进程都通过 application port 接入，领域服务不直接导入这些实现。

依赖方向必须是

```text
contracts <- domain <- application <- adapters/delivery
```

`math_ir_type_checker`、`dimension_checker` 和 `well_definedness` 不得导入 Lean、SymPy、数据库、Web 或 AI 适配器。`declaration_emitter` 不得读取 `latex_raw`、自然语言陈述或 AI 原始响应。

## 11. 迁移规则

1. 现有无版本 IR 统一标记为 `logic-ir-v1`，不得冒充 `math-ir-v2`。
2. 不对旧 atom 字符串进行自动数学解释；升级必须重新产生候选并人工确认。
3. `SymbolInterpretationCandidate.sort/domain/unit` 保留为展示兼容字段，新增 `type_ir/dimension_ir` 才是编译权威来源。
4. `ConditionCandidate.formal_expression/formal_language` 保留兼容读取，新增 `predicate_ir` 才能进入 v2 编译。
5. `ConfirmedFormalization` 新增 `confirmed_expressions` 和 `ir_version`；内容哈希必须覆盖它们。
6. `LeanCompiler` 必须显式分派版本：`logic-ir-v1` 只能走命题骨架并标记 `propositional-only`，`math-ir-v2` 才能走数学发射；不得在数学编译失败时回退到命题骨架。
7. API 和报告必须显示证明层级：`propositional-only`、`mathematical`、`unsupported`，不能统一显示为 `proved`。

## 12. 最低测试矩阵

阶段五验收至少通过以下测试：

| 类别 | 正例 | 必须拒绝的反例 |
|---|---|---|
| 词法完整性 | `\frac{x}{y}` | 含未消费字符或未知命令 |
| 符号 | 已声明 `x : Real` | 未声明 `y` |
| 类型 | `x + 1 : Real`，字面量按上下文定型 | `Real + Function` |
| 量纲与单位 | 同量纲且已归一到规范单位 | 长度与时间相加，或米和厘米未换算就比较数值 |
| 除法 | 条件中有 `x ≠ 0` | 分母非零义务未解决 |
| 函数 | `f : Real -> Real` 且 `f(x)` | 参数数量或类型错误 |
| 导数 | 有 `differentiable_at f x` 条件的 `deriv f x` | 对普通实数求导或缺少可导条件 |
| 近似 | 明确绝对误差且 `epsilon >= 0` | 裸 `a approx b` |
| 逻辑模板 | 覆盖、分支、互斥分别建任务 | 把三者压成一个等式 |
| Lean 发射 | 有理恒等式真实通过固定 Lean | 把等式名称声明为 `Prop` |
| 安全 | 合法稳定标识符 | IR 字符串注入 Lean 命令 |
| 确定性 | 重复编译字节相同 | 输出含时间或遍历偶然顺序 |

此外必须有一个端到端黄金样例覆盖：原始 LaTeX 引用、AI 数学表达式候选、类型和定义域诊断、人工确认、确定性定理声明、真实 Lean 运行以及版本化证据。只有命题骨架合同测试不能作为数学编译验收。

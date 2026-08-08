# 级联 PWFA 中，匹配束的 betatron 辐射是否会造成能量上限

## 结论先行

对当前级联机制

\[
(D_N,W_N)\longrightarrow D_{N+1}=W_N^{\rm out},
\]

即每一级重新注入低能 witness，而本级 witness 加速后成为下一级 driver，答案是：

\[
\boxed{
\text{即使束流完全匹配、完全对中、没有 hosing，有限发射度仍会产生 betatron 辐射。}
}
\]

在《优先保证driver的横向自相似性.md》的设计中，若保持

\[
S_{r,D,N}=k_{p,N}\sigma_{r,D,N}=S_D
\]

不变，则匹配 driver 的辐射与有用纵向场之比为

\[
\boxed{
\mathcal R_{D,N}
=
\frac{r_eS_D^2}{3\xi_D}
k_{p,N}\gamma_{D,N}^2
}.
\]

这里 \(\xi_D\) 表示 driver 所见减速场相对于 \(m_ec^2k_p/e\) 的比例。只要当前方案仍满足

\[
k_{p,N}=k_{p,0}a^N,
\qquad
\gamma_{D,N}\simeq R^{N-1}\Delta\gamma_{W,0},
\qquad
a=\frac{R}{\eta_E}>1,
\]

就有

\[
\boxed{
\mathcal R_{D,N}\propto a^N R^{2(N-1)}.
}
\]

因此它随级数指数增长。若要求各级仍保持文档规定的有限发射度和固定 \(S_D\)，无限级联时，它必然在有限级数达到 \(\mathcal R_{D,N}\sim1\)。这给当前自相似设计带来一个条件性的辐射能量上限。

但是这不是对所有 PWFA 都成立的普适能量上限。降低 \(k_p\)、降低 \(S_D\)、使用更弱的聚焦结构或改变逐级密度缩放，都能推高这个上限；代价分别是更长的加速距离、更苛刻的发射度和束斑要求，或更困难的横向稳定性控制。

---

## 1. 先区分两个容易混淆的概念

“匹配束”只表示束包络不振荡，并不表示每个电子都在轴线上。

匹配条件是

\[
\frac{d\sigma_x}{dz}=0,
\qquad
\frac{d^2\sigma_x}{dz^2}=0.
\]

只要归一化发射度

\[
\epsilon_n>0,
\]

束内电子就具有横向位置和横向动量分布。单个电子仍围绕轴线做 betatron 振荡。因此：

\[
\boxed{
\text{包络匹配消除的是包络振荡，不是单粒子的 betatron 振荡。}
}
\]

只有理想化的

\[
\epsilon_n=0,
\qquad r=0,
\qquad x_c=y_c=0
\]

冷束才没有这种辐射。真实有限发射度束即使完全匹配和完全对中，也存在不可忽略的平均 \(r^2\)。

本文只计算等离子体内匹配 betatron 运动造成的辐射，不包括 chicane、弯转磁铁、级间最终聚焦系统和失配振荡产生的额外辐射。因此本文得到的是理想情况下的最低辐射负担。

---

## 2. 记号：避免两个 \(\eta\) 混用

原级联文档中，能量传递效率记作 \(\eta\)。辐射讨论中，加速场占波破场的比例也常被记作 \(\eta\)。二者不是同一个量。本文改记为

\[
R\equiv \mathrm{TR},
\qquad
\eta_E\equiv\text{driver 到 witness 的能量传递效率},
\]

\[
a\equiv\frac{R}{\eta_E},
\qquad
k_{p,N}=k_{p,0}a^N,
\]

以及

\[
\xi_W\equiv
\frac{eE_{z,W}}{m_ec^2k_{p,N}},
\qquad
\xi_D\equiv
\frac{e|E_{z,D}|}{m_ec^2k_{p,N}}.
\]

这里 \(\xi_W\) 是 witness 的无量纲加速场，\(\xi_D\) 是 driver 的无量纲减速场。

---

## 3. 离子柱中的 betatron 运动

在线性离子柱聚焦区，横向力为

\[
F_x=-\frac{m_e\omega_p^2}{2}x,
\qquad
F_y=-\frac{m_e\omega_p^2}{2}y,
\]

其中

\[
\omega_p=\sqrt{\frac{n_pe^2}{m_e\varepsilon_0}},
\qquad
k_p=\frac{\omega_p}{c}.
\]

对超相对论电子，\(p_z\simeq\gamma m_ec\)，并且 \(dz\simeq c\,dt\)。由

\[
\frac{d}{dt}(\gamma m_e\dot x)=F_x
\]

在一个 betatron 周期内把 \(\gamma\) 视为缓慢变化量，得到

\[
\frac{d^2x}{dz^2}+\frac{k_p^2}{2\gamma}x=0.
\]

因此 betatron 波数是

\[
\boxed{
k_\beta=\frac{k_p}{\sqrt{2\gamma}}.
}
\]

横向加速度为

\[
a_x=c^2\frac{d^2x}{dz^2}
=-\frac{c^2k_p^2}{2\gamma}x,
\]

\[
a_y=-\frac{c^2k_p^2}{2\gamma}y.
\]

所以

\[
a_\perp^2
=a_x^2+a_y^2
=\frac{c^4k_p^4}{4\gamma^2}r^2,
\qquad
r^2=x^2+y^2.
\]

---

## 4. 单电子辐射功率

横向加速度与速度近似垂直时，相对论 Liénard 辐射功率为

\[
P_{\rm rad}
=
\frac{e^2\gamma^4a_\perp^2}
{6\pi\varepsilon_0c^3}.
\]

代入横向加速度：

\[
P_{\rm rad}
=
\frac{e^2c}{24\pi\varepsilon_0}
k_p^4\gamma^2r^2.
\]

利用经典电子半径

\[
r_e=\frac{e^2}{4\pi\varepsilon_0m_ec^2},
\]

得到

\[
\boxed{
P_{\rm rad}
=
\frac{r_em_ec^3}{6}
k_p^4\gamma^2r^2.
}
\]

这已经说明，即使没有任何 hosing，单电子只要有非零 betatron 振幅，就会辐射。

---

## 5. 完全匹配圆束的平均辐射

对称圆束在每个横向方向具有相同的归一化发射度 \(\epsilon_n\)。几何发射度为

\[
\epsilon=\frac{\epsilon_n}{\gamma}.
\]

在常聚焦通道中，匹配 beta 函数为

\[
\beta_m=\frac1{k_\beta}.
\]

因此单方向均方束斑为

\[
\sigma_x^2
=\epsilon\beta_m
=\frac{\epsilon_n}{\gamma k_\beta}
=\frac{\sqrt2\,\epsilon_n}{k_p\sqrt\gamma}.
\]

圆束满足

\[
\langle r^2\rangle
=\langle x^2+y^2\rangle
=2\sigma_x^2
=\frac{2\sqrt2\,\epsilon_n}{k_p\sqrt\gamma}.
\]

平均辐射能损率是

\[
\left.\frac{d\gamma}{dz}\right|_{\rm rad}
=-\frac{\langle P_{\rm rad}\rangle}{m_ec^3}.
\]

代入上式：

\[
\begin{aligned}
\left.\frac{d\gamma}{dz}\right|_{\rm rad}
&=-\frac{r_e}{6}k_p^4\gamma^2\langle r^2\rangle\\
&=-\frac{r_e}{6}k_p^4\gamma^2
\frac{2\sqrt2\epsilon_n}{k_p\sqrt\gamma}.
\end{aligned}
\]

所以

\[
\boxed{
\left.\frac{d\gamma}{dz}\right|_{\rm rad}
=
-\frac{\sqrt2}{3}
r_e\epsilon_nk_p^3\gamma^{3/2}.
}
\]

这是“完全匹配、完全对中”情况下的结果；并没有使用失配或 hosing 振幅。

---

## 6. 一般匹配束的瞬时辐射上限

witness 的纵向加速率为

\[
\left.\frac{d\gamma}{dz}\right|_{\rm acc}
=\xi_Wk_p.
\]

定义辐射损失率与加速率之比

\[
\mathcal R
\equiv
\frac{
\left|d\gamma/dz\right|_{\rm rad}
}{
\left|d\gamma/dz\right|_{\rm acc}
}.
\]

于是

\[
\boxed{
\mathcal R(\gamma)
=
\frac{\sqrt2}{3\xi_W}
r_e\epsilon_nk_p^2\gamma^{3/2}.
}
\]

净能量演化为

\[
\boxed{
\frac{d\gamma}{dz}
=
\xi_Wk_p
-\frac{\sqrt2}{3}
r_e\epsilon_nk_p^3\gamma^{3/2}.
}
\]

若在所考察的一段传播中把 \(\epsilon_n\) 近似视为不变，当 \(\mathcal R=1\) 时，辐射损失率等于加速率，净加速为零。对给定的 \(\epsilon_n\) 和 \(k_p\)，相应能量为

\[
\boxed{
\gamma_{\rm rad}
=
\left(
\frac{3\xi_W}
{\sqrt2r_e\epsilon_nk_p^2}
\right)^{2/3}.
}
\]

这是某一固定等离子体级、某一固定发射度下的辐射平衡能量。它首先是“固定发射度近似开始完全失效”的判据，不应脱离这个前提称为所有电子都不能超过的绝对能量。

---

## 7. 用原文的无量纲束斑 \(S_r\) 改写

原文定义的是单方向 rms 束斑对应的

\[
S_r\equiv k_p\sigma_x.
\]

由匹配关系

\[
\sigma_x^2
=\frac{\sqrt2\epsilon_n}{k_p\sqrt\gamma}
\]

得到

\[
S_r^2
=\sqrt2\frac{k_p\epsilon_n}{\sqrt\gamma}.
\]

因此

\[
\epsilon_n
=\frac{S_r^2}{\sqrt2}
\frac{\sqrt\gamma}{k_p}.
\]

把它代入匹配束的辐射损失率：

\[
\begin{aligned}
\left|\frac{d\gamma}{dz}\right|_{\rm rad}
&=
\frac{\sqrt2}{3}r_e
\left(
\frac{S_r^2}{\sqrt2}
\frac{\sqrt\gamma}{k_p}
\right)
k_p^3\gamma^{3/2}\\
&=\frac{r_eS_r^2}{3}k_p^2\gamma^2.
\end{aligned}
\]

所以

\[
\boxed{
\left|\frac{d\gamma}{dz}\right|_{\rm rad}
=\frac{r_eS_r^2}{3}k_p^2\gamma^2
}
\]

以及

\[
\boxed{
\mathcal R
=\frac{r_eS_r^2}{3\xi}
k_p\gamma^2.
}
\]

这条式子直接回答了当前问题：保持匹配无量纲束斑 \(S_r\) 不变，并不能消除辐射；此时辐射相对纵向场按

\[
\boxed{
\mathcal R\propto k_p\gamma^2
}
\]

增长。

令 \(\mathcal R=1\)，得到在要求维持给定 \(S_r\) 和 \(k_p\) 时的条件能量上限

\[
\boxed{
\gamma_{\rm lim}(S_r,k_p)
=
\left(
\frac{3\xi}{r_eS_r^2k_p}
\right)^{1/2}.
}
\]

它与上一节的 \(\gamma_{\rm rad}\) 不矛盾：上一节把 \(\epsilon_n\) 作为给定量；这里把 \(S_r\) 作为给定量，而为了保持固定 \(S_r\)，所要求的 \(\epsilon_n\) 本身随 \(\sqrt\gamma/k_p\) 变化。

---

## 8. 代入当前 witness \(\rightarrow\) driver 的级联设计

第 \(N\) 级 witness 的目标出口能量为

\[
\gamma_{f,N}
=\gamma_{D,N+1}
=\gamma_i+R^N\Delta\gamma_{W,0}.
\]

为了让它在下一级成为具有固定 \(S_D\) 的 driver，《优先保证driver的横向自相似性.md》要求

\[
\boxed{
\epsilon_{n,W,N}
=
\frac{S_D^2}{\sqrt2}
\frac{\sqrt{\gamma_{f,N}}}{k_{p,N+1}}
}
\]

并且

\[
k_{p,N+1}=ak_{p,N}.
\]

在第 \(N\) 级出口，它尚处在 \(k_{p,N}\) 的等离子体中，所以出口无量纲束斑为

\[
S_{r,W,N}^{\rm exit}
=\frac{S_D}{\sqrt a}.
\]

因此第 \(N\) 级 witness 在出口能量处的辐射比为

\[
\begin{aligned}
\mathcal R_{W,N}^{\rm out}
&=
\frac{r_e}{3\xi_W}
\left(S_{r,W,N}^{\rm exit}\right)^2
k_{p,N}\gamma_{f,N}^2\\
&=
\frac{r_eS_D^2}{3\xi_Wa}
k_{p,N}\gamma_{f,N}^2.
\end{aligned}
\]

即

\[
\boxed{
\mathcal R_{W,N}^{\rm out}
=
\frac{r_eS_D^2}{3\xi_Wa}
k_{p,0}a^N
\left(\gamma_i+R^N\Delta\gamma_{W,0}\right)^2.
}
\]

在高能级极限

\[
R^N\Delta\gamma_{W,0}\gg\gamma_i
\]

下，

\[
\boxed{
\mathcal R_{W,N}^{\rm out}
\simeq
\frac{r_eS_D^2k_{p,0}}{3\xi_Wa}
(aR^2)^N
(\Delta\gamma_{W,0})^2.
}
\]

因为通常

\[
a>1,
\qquad
R>1,
\]

所以

\[
aR^2>1.
\]

这证明：在每一级都仍能实现规定发射度、而辐射尚不足以显著改变相空间分布的范围内，

\[
\boxed{
\text{即使逐级降低 witness 发射度以保持下一代 driver 的 }S_D,
\text{辐射相对损失仍会逐级指数增大。}
}
\]

发射度逐级减小确实有帮助，但它只把一般的

\[
\mathcal R\propto\epsilon_nk_p^2\gamma^{3/2}
\]

改写成固定 \(S_r\) 条件下的

\[
\mathcal R\propto k_p\gamma^2;
\]

它没有抵消同时增长的等离子体密度和束流能量。

---

## 9. driver 自身的辐射与效率损失

第 \(N\) 级入口 driver 按原设计满足

\[
S_{r,D,N}=S_D.
\]

它的入口辐射与有用减速场之比为

\[
\boxed{
\mathcal R_{D,N}^{\rm in}
=
\frac{r_eS_D^2}{3\xi_D}
k_{p,N}\gamma_{D,N}^2.
}
\]

代入

\[
k_{p,N}=k_{p,0}a^N,
\qquad
\gamma_{D,N}
=\gamma_i+R^{N-1}\Delta\gamma_{W,0},
\]

得到

\[
\boxed{
\mathcal R_{D,N}^{\rm in}
=
\frac{r_eS_D^2k_{p,0}}{3\xi_D}
a^N
\left(
\gamma_i+R^{N-1}\Delta\gamma_{W,0}
\right)^2.
}
\]

高能级极限下

\[
\boxed{
\mathcal R_{D,N}^{\rm in}
\propto a^NR^{2(N-1)}.
}
\]

driver 的总能量损失由两部分组成：

\[
-\frac{d\gamma_D}{dz}
=
\underbrace{\xi_Dk_{p,N}}_{\text{进入等离子体尾场的有用能量}}
+
\underbrace{
\left|\frac{d\gamma_D}{dz}\right|_{\rm rad}
}_{\text{直接变成光子的无用能量}}.
\]

如果只作局部比较，driver 损失能量中能够进入尾场的比例为

\[
f_{\rm wake}
=
\frac{\xi_Dk_p}
{\xi_Dk_p+|d\gamma_D/dz|_{\rm rad}}
=
\frac1{1+\mathcal R_D}.
\]

所以当

\[
\mathcal R_D=1
\]

时，driver 局部损失的能量最多只有一半进入尾场，另一半直接辐射掉。若再乘上尾场到 witness 的传递效率，实际到达 witness 的比例只会更低。即使 witness 尚能继续净加速，级联的能量传递效率也已经严重下降。

---

## 10. 每一级的累计辐射损失

在第 \(N\) 级内，暂时把 \(k_{p,N}\)、\(\xi_W\) 和 \(\epsilon_{n,W,N}\) 视为常数。若辐射尚小，可先用无辐射轨道

\[
\frac{d\gamma}{dz}\simeq\xi_Wk_{p,N},
\qquad
dz=\frac{d\gamma}{\xi_Wk_{p,N}}.
\]

于是

\[
\begin{aligned}
\Delta\gamma_{{\rm rad},N}
&=
\int_{\gamma_i}^{\gamma_{f,N}}
\frac{\sqrt2}{3}
r_e\epsilon_{n,W,N}k_{p,N}^3\gamma^{3/2}
\frac{d\gamma}{\xi_Wk_{p,N}}\\
&=
\frac{2\sqrt2}{15\xi_W}
r_e\epsilon_{n,W,N}k_{p,N}^2
\left(
\gamma_{f,N}^{5/2}-\gamma_i^{5/2}
\right).
\end{aligned}
\]

无辐射目标增益为

\[
\Delta\gamma_{W,N}
=\gamma_{f,N}-\gamma_i.
\]

又因为

\[
\mathcal R_{W,N}^{\rm out}
=
\frac{\sqrt2}{3\xi_W}
r_e\epsilon_{n,W,N}k_{p,N}^2
\gamma_{f,N}^{3/2},
\]

所以

\[
\boxed{
\frac{\Delta\gamma_{{\rm rad},N}}
{\Delta\gamma_{W,N}}
\simeq
\frac25\mathcal R_{W,N}^{\rm out}
\frac{1-(\gamma_i/\gamma_{f,N})^{5/2}}
{1-\gamma_i/\gamma_{f,N}}.
}
\]

在

\[
\gamma_{f,N}\gg\gamma_i
\]

时，化为

\[
\boxed{
\frac{\Delta\gamma_{{\rm rad},N}}
{\Delta\gamma_{W,N}}
\simeq
\frac25\mathcal R_{W,N}^{\rm out}.
}
\]

这只是 \(\mathcal R\ll1\) 时的一阶近似。当 \(\mathcal R\) 接近 1 时，必须同时求解纵向能量、横向振幅和发射度的变化。只写

\[
\frac{d\gamma}{dz}
=
\xi_Wk_p
-\frac{\sqrt2}{3}r_e\epsilon_nk_p^3\gamma^{3/2},
\]

仍不构成封闭问题，因为此时 \(\epsilon_n\) 也会受到辐射阻尼和离散光子反冲的影响；不能再用无辐射轨道或恒定发射度代替真实束流演化。

---

## 11. 保持原自相似设计的最大级数估计

先规定允许的最大辐射比

\[
0<\mathcal R_{\max}\ll1.
\]

对 witness 出口，在高能级近似下令

\[
\mathcal R_{W,N}^{\rm out}=\mathcal R_{\max}.
\]

由

\[
\mathcal R_{\max}=
\frac{r_eS_D^2k_{p,0}}{3\xi_Wa}
(aR^2)^N
(\Delta\gamma_{W,0})^2
\]

得到

\[
\boxed{
N_{\rm rad}^{(W)}
\simeq
\frac{
\ln\!\left[
\dfrac{3\xi_Wa\mathcal R_{\max}}
{r_eS_D^2k_{p,0}(\Delta\gamma_{W,0})^2}
\right]
}
{
\ln(aR^2)
}.
}
\]

实际允许的最后整数级应小于这个连续估计值。取 \(\mathcal R_{\max}=1\) 只给出形式上的净加速边界；若要让原无辐射自相似递推仍然准确，必须取远小于 1 的容许值。

对应目标能量近似为

\[
\boxed{
\gamma_{\max}^{(W)}
\simeq
R^{N_{\rm rad}^{(W)}}
\Delta\gamma_{W,0}.
}
\]

也可以消去 \(N\)。高能级时

\[
\gamma_{f,N}\simeq R^N\Delta\gamma_{W,0},
\]

所以

\[
a^N
=
\left(
\frac{\gamma_{f,N}}{\Delta\gamma_{W,0}}
\right)^{\ln a/\ln R}.
\]

因此

\[
\mathcal R_{W}^{\rm out}(\gamma)
\simeq
\frac{r_eS_D^2k_{p,0}}{3\xi_Wa}
(\Delta\gamma_{W,0})^{-q}
\gamma^{2+q},
\qquad
q\equiv\frac{\ln a}{\ln R}.
\]

令它等于 \(\mathcal R_{\max}\)：

\[
\boxed{
\gamma_{\max}^{(W)}
\simeq
\left[
\frac{3\xi_Wa\mathcal R_{\max}}
{r_eS_D^2k_{p,0}}
(\Delta\gamma_{W,0})^q
\right]^{1/(2+q)}.
}
\]

这个公式最清楚地显示：由于当前方案让 \(k_p\) 也随能量上升，辐射比不是普通固定密度情况下的 \(\gamma^2\)，而是更快的

\[
\boxed{
\mathcal R_W^{\rm out}\propto\gamma^{2+q},
\qquad q>0.
}
\]

---

## 12. 与《优先保证driver的横向自相似性.md》的逐项比较

### 原文中仍然正确的部分

在忽略辐射、非线性和粒子损失时，以下关系在几何上和匹配条件上成立：

\[
\epsilon_{n,W,N}
=
\frac{S_D^2}{\sqrt2}
\frac{\sqrt{\gamma_{D,N+1}}}{k_{p,N+1}},
\]

\[
S_{r,W,N}^{\rm exit}=\frac{S_D}{\sqrt a},
\]

以及级间匹配需要

\[
\sigma_{r,D,N+1}
=\frac1{\sqrt a}
\sigma_{r,W,N}^{\rm exit}.
\]

这说明可以通过逐级选择 witness 发射度和调整 Twiss 参数，让下一代 driver 具有所需的匹配束斑。

### 原文没有包含的部分

原文使用了

\[
\epsilon_{n,D,N+1}=\epsilon_{n,W,N}
\]

并假定目标出口能量

\[
\gamma_{D,N+1}
=\gamma_i+R^N\Delta\gamma_{W,0}
\]

能够实现，但没有把匹配 betatron 辐射放入能量方程。加入辐射后，真实出口能量必须满足

\[
\boxed{
\frac{d\gamma}{dz}
=
\xi_Wk_{p,N}
-\frac{\sqrt2}{3}
r_e\epsilon_{n,W,N}k_{p,N}^3\gamma^{3/2}.
}
\]

因此原目标能量只有在

\[
\mathcal R_{W,N}^{\rm out}\ll1
\]

时才近似成立。随着级数增加，会依次出现：

\[
\mathcal R\ll1:
\quad
\text{原自相似公式近似有效；}
\]

\[
\mathcal R\sim0.1:
\quad
\text{效率和出口能量已出现需要修正的偏差；}
\]

\[
\mathcal R\sim1:
\quad
\text{辐射与纵向场同量级，原递推关系失效；}
\]

\[
\mathcal R>1:
\quad
\text{在规定发射度保持不变的模型中，该级目标出口能量不能通过增加长度达到。}
\]

原因是增加长度同时也增加辐射；在恒定发射度模型中，当净梯度已经为零时，更长的级不会继续提高能量。真实束流可能因辐射而降低横向振幅，从而使损失项减小，但这样它的发射度和 \(S_r\) 已经偏离原设计，不能再用原递推关系描述。

---

## 13. 它是否等同于 hosing 上限

不等同。

理想匹配且束流质心在轴线上时

\[
x_c(z)=y_c(z)=0,
\]

有限发射度仍给出

\[
\langle r^2\rangle>0,
\]

所以有匹配 betatron 辐射，但没有相干质心 hosing。也就是说：

\[
\boxed{
\text{本文的辐射上限不需要 hosing 才存在。}
}
\]

反过来，hosing、对准误差或失配会给每个切片增加质心偏移和包络振幅。若把电子位置分解为

\[
x=x_c+\delta x,
\qquad
y=y_c+\delta y,
\]

且束内坐标满足

\[
\langle\delta x\rangle
=\langle\delta y\rangle=0,
\]

则

\[
\langle r^2\rangle
=x_c^2+y_c^2
+\langle\delta x^2+\delta y^2\rangle.
\]

因此额外辐射相对于理想匹配束的放大因子为

\[
\boxed{
\frac{P_{\rm rad}}
{P_{\rm rad}^{\rm matched}}
=
1+
\frac{x_c^2+y_c^2}
{2\sigma_x^2}
}
\]

；若还有包络失配，则分母中的内禀均方半径也会随传播距离振荡并增大其平均值。

所以 hosing 不是这个上限的来源，但会把实际上限进一步降低。辐射产生的切片间能量差又会改变

\[
k_\beta=\frac{k_p}{\sqrt{2\gamma}},
\qquad
\frac{\delta k_\beta}{k_\beta}
=-\frac12\frac{\delta\gamma}{\gamma},
\]

从而反过来影响切片相位和 hosing。这是更高一级的耦合效应，不应与本文已经存在的理想匹配辐射混为一谈。

---

## 14. 经典公式的适用条件

上述推导使用经典连续辐射公式。量子参数为

\[
\chi
=
\frac{\gamma\lambda_Ck_p^2r}{2},
\qquad
\lambda_C=\frac{\hbar}{m_ec}.
\]

对匹配圆束，\(\sqrt{\langle r^2\rangle}=\sqrt2\sigma_x\)，而 \(S_r=k_p\sigma_x\)，所以 rms 量级为

\[
\boxed{
\chi_{\rm rms}
\simeq
\frac{\gamma\lambda_Ck_pS_r}{\sqrt2}.
}
\]

必须同时检查

\[
\chi_{\rm rms}\ll1.
\]

若 \(\chi\) 接近 1，平均辐射功率需要量子修正，光子发射的离散性还会增加随机能散。此时经典结果不能再作为精确上限，但“高能量、高密度聚焦导致严重辐射”这一结论不会消失。

---

## 15. 对当前机制最准确的判断

### 第一层结论：是否存在上限

在以下假设同时成立时：

\[
k_{p,N}=k_{p,0}a^N,
\qquad
a>1,
\]

\[
\gamma_{D,N}\sim R^{N-1},
\qquad
R>1,
\]

\[
S_{r,D,N}=S_D>0,
\]

则

\[
\mathcal R_{D,N}\propto a^NR^{2(N-1)}
\]

必然在有限级数达到 1。因此：

\[
\boxed{
\text{当前无限递归的自相似缩放，确实仅由理想匹配 betatron 辐射就会遇到有限能量上限。}
}
\]

### 第二层结论：它是不是不可改变的基本物理上限

不是。该上限依赖

\[
S_D,quad k_{p,0},quad a,quad R,quad \xi_D,quad \xi_W,quad
\Delta\gamma_{W,0}.
\]

尤其是当前方案中的

\[
k_{p,N}\propto a^N
\]

会使高能级等离子体越来越稠密，而辐射比含有

\[
\mathcal R\propto k_p\gamma^2.
\]

因此“能量越高，反而使用越高密度”正是辐射迅速恶化的核心原因。

### 第三层结论：保持 driver 横向自相似是否解决问题

不能。保持

\[
S_{r,D,N}=S_D
\]

解决的是 driver 的几何横向模板问题，却没有解决能量方程。它使分析变得简单，但得到的正是

\[
\mathcal R_{D,N}
=\frac{r_eS_D^2}{3\xi_D}k_{p,N}\gamma_{D,N}^2.
\]

所以横向自相似与低辐射不是同一件事。

---

## 16. 设计上应使用的判据

对每一级至少计算以下四个量。

### witness 出口瞬时辐射比

\[
\boxed{
\mathcal R_{W,N}^{\rm out}
=
\frac{r_eS_D^2}{3\xi_Wa}
k_{p,N}\gamma_{D,N+1}^2.
}
\]

### driver 入口瞬时辐射比

\[
\boxed{
\mathcal R_{D,N}^{\rm in}
=
\frac{r_eS_D^2}{3\xi_D}
k_{p,N}\gamma_{D,N}^2.
}
\]

### witness 本级累计辐射比例

\[
\boxed{
f_{{\rm rad},W,N}
\simeq
\frac25\mathcal R_{W,N}^{\rm out}
\frac{1-(\gamma_i/\gamma_{D,N+1})^{5/2}}
{1-\gamma_i/\gamma_{D,N+1}},
}
\]

仅在 \(\mathcal R\ll1\) 时使用。

### 量子参数

\[
\boxed{
\chi_{{\rm rms},N}
\simeq
\frac{\gamma\lambda_Ck_{p,N}S_r}{\sqrt2}.
}
\]

若希望辐射只作为小修正，而不是主导机制，工程上不应等到 \(\mathcal R=1\) 才停止。更合理的是预先规定一个容许值，例如

\[
\mathcal R_{D,N}<\mathcal R_{\max},
\qquad
\mathcal R_{W,N}<\mathcal R_{\max},
\qquad
\mathcal R_{\max}\ll1,
\]

再由此反求最大级数和最大能量。

---

## 17. 数值算例：第零级密度 \(10^{15}\,\mathrm{cm^{-3}}\)、能量 \(10\,\mathrm{GeV}\)、发射度 \(20\,\mathrm{mm\,mrad}\)

只有这三个初始量还不能唯一确定级联上限，因为还缺少 \(R\)、\(\eta_E\)、\(\xi_D\)、\(\xi_W\) 和第零级能量增益。为了给出一个具体数字，先采用一组明确且偏乐观的基准参数：

\[
R=2,
\qquad
\eta_E=1,
\qquad
a=\frac{R}{\eta_E}=2,
\qquad
\xi_D=\xi_W=1,
\]

并令第零级 witness 从 \(10\,\mathrm{GeV}\) 增益 \(10\,\mathrm{GeV}\)，即

\[
\Delta E_{W,0}=10\,\mathrm{GeV}.
\]

初始量为

\[
n_{p,0}=10^{15}\,\mathrm{cm^{-3}}=10^{21}\,\mathrm{m^{-3}},
\]

\[
E_{D,0}=E_{W,0}^{\rm in}=10\,\mathrm{GeV},
\qquad
\epsilon_{n,0}=20\,\mathrm{mm\,mrad}=2.0\times10^{-5}\,\mathrm m.
\]

由

\[
k_{p,0}
=\frac1c\sqrt{\frac{n_{p,0}e^2}{m_e\varepsilon_0}}
\]

得到

\[
\boxed{k_{p,0}=5.95\times10^3\,\mathrm{m^{-1}}.}
\]

相应波破场为

\[
E_0=\frac{m_ec^2k_{p,0}}e
=3.04\,\mathrm{GV/m}.
\]

初始洛伦兹因子为

\[
\gamma_0=\frac{10\times10^9}{0.510999\times10^6}
=1.957\times10^4.
\]

初始匹配无量纲束斑满足

\[
S_D^2
=\sqrt2\frac{k_{p,0}\epsilon_{n,0}}{\sqrt{\gamma_0}},
\]

所以

\[
\boxed{S_D=3.47\times10^{-2}.}
\]

相应的单方向 rms 匹配束斑为

\[
\boxed{\sigma_{x,0}=\frac{S_D}{k_{p,0}}=5.83\,\mu\mathrm m.}
\]

第零级入口的瞬时辐射比只有

\[
\begin{aligned}
\mathcal R_0
&=\frac{r_eS_D^2}{3}k_{p,0}\gamma_0^2\\
&=2.58\times10^{-6}.
\end{aligned}
\]

所以 \(10\,\mathrm{GeV}\) 和 \(10^{15}\,\mathrm{cm^{-3}}\) 本身完全不受 betatron 辐射限制。

在上述基准假设下，逐级量为

\[
n_{p,N}=10^{15}\times4^N\,\mathrm{cm^{-3}},
\]

\[
E_{D,N}=10+10\times2^{N-1}\,\mathrm{GeV}
\qquad(N\ge1),
\]

而保持 \(S_D\) 所需的 driver 发射度为

\[
\epsilon_{n,D,N}
=20\,
\frac{\sqrt{E_{D,N}/10\,\mathrm{GeV}}}{2^N}
\;\mathrm{mm\,mrad}.
\]

代入

\[
\mathcal R_{D,N}
=\mathcal R_0\,2^N
\left(\frac{E_{D,N}}{10\,\mathrm{GeV}}\right)^2
\]

得到：

| 级数 \(N\) | driver 能量 | 等离子体密度 \(\mathrm{cm^{-3}}\) | 所需发射度 \(\mathrm{mm\,mrad}\) | \(\mathcal R_{D,N}\) |
|---:|---:|---:|---:|---:|
| 0 | \(10\,\mathrm{GeV}\) | \(1.00\times10^{15}\) | 20.0 | \(2.58\times10^{-6}\) |
| 1 | \(20\,\mathrm{GeV}\) | \(4.00\times10^{15}\) | 14.1 | \(2.06\times10^{-5}\) |
| 2 | \(30\,\mathrm{GeV}\) | \(1.60\times10^{16}\) | 8.66 | \(9.27\times10^{-5}\) |
| 3 | \(50\,\mathrm{GeV}\) | \(6.40\times10^{16}\) | 5.59 | \(5.15\times10^{-4}\) |
| 4 | \(90\,\mathrm{GeV}\) | \(2.56\times10^{17}\) | 3.75 | \(3.34\times10^{-3}\) |
| 5 | \(170\,\mathrm{GeV}\) | \(1.024\times10^{18}\) | 2.58 | \(2.38\times10^{-2}\) |
| 6 | \(330\,\mathrm{GeV}\) | \(4.096\times10^{18}\) | 1.80 | \(1.80\times10^{-1}\) |
| 7 | \(650\,\mathrm{GeV}\) | \(1.638\times10^{19}\) | 1.26 | \(1.39\) |

因此，按离散级数判断：

\[
\boxed{
N=6:\quad E_D\simeq330\,\mathrm{GeV},\quad
n_p\simeq4.1\times10^{18}\,\mathrm{cm^{-3}},\quad
\mathcal R_D\simeq0.18.
}
\]

此时辐射还没有完全抵消减速场，但已经不是小修正。若把该级近似看作从低能加速到出口，累计辐射比例的低损失估计为

\[
f_{\rm rad}\simeq\frac25\mathcal R\simeq7.2\%.
\]

下一代设计值则是

\[
\boxed{
N=7:\quad E_D\simeq650\,\mathrm{GeV},\quad
n_p\simeq1.64\times10^{19}\,\mathrm{cm^{-3}},\quad
\mathcal R_D\simeq1.39.
}
\]

这表示在保持规定发射度和 \(S_D\) 的模型内，该级入口的辐射损失率已经大于有用减速率，原自相似递推不能成立。

把级数暂时当作连续变量，解

\[
\mathcal R_D(N)=1
\]

得到

\[
\boxed{
N_*\simeq6.84,
\qquad
E_*\simeq582\,\mathrm{GeV},
\qquad
n_{p,*}\simeq1.31\times10^{19}\,\mathrm{cm^{-3}}.
}
\]

这就是该基准模型的形式辐射平衡边界。它不是合理的工作点，因为在达到 \(\mathcal R=1\) 之前，效率和能散早已恶化。

若采用更实用的容许值：

\[
\mathcal R_{\max}=0.01
\]

对应连续估计

\[
\boxed{
E\simeq128\,\mathrm{GeV},
\qquad
n_p\simeq5.6\times10^{17}\,\mathrm{cm^{-3}};
}
\]

而

\[
\mathcal R_{\max}=0.1
\]

对应

\[
\boxed{
E\simeq272\,\mathrm{GeV},
\qquad
n_p\simeq2.75\times10^{18}\,\mathrm{cm^{-3}}.
}
\]

所以对这组假设，最诚实的数值结论是：

\[
\boxed{
\begin{aligned}
&\text{若要求辐射低于约 }1\%\text{ 的瞬时纵向功率：上限约 }100\!-!130\,\mathrm{GeV};\\
&\text{若容许约 }10\%\text{：上限约 }270\!-!330\,\mathrm{GeV};\\
&\text{形式上的 }\mathcal R=1\text{ 边界：约 }580\,\mathrm{GeV};\\
&\text{第七级 }650\,\mathrm{GeV}\text{ 的设计点已经越过该边界。}
\end{aligned}
}
\]

这些数字高度依赖假设。特别是若能量传递效率小于 1，则

\[
a=\frac{R}{\eta_E}>2,
\]

密度增长更快，实际辐射上限会比上面的乐观估计更低。反之，如果不再要求

\[
n_{p,N}=n_{p,0}a^{2N},
\]

而让高能级保持低密度，辐射上限可以显著提高。

---

## 18. 加入辐射阻尼后，真正应该怎样求上限

前面的固定发射度估计只能定位“原自相似设计开始失效”的位置。加入经典辐射阻尼后，不能再用一个代数式直接求绝对上限，而要逐级积分耦合方程。

### 18.1 最小闭合方程组

在第 \(N\) 级内，若等离子体密度和无量纲加速场近似恒定，定义

\[
A_N\equiv\frac{\sqrt2}{3}r_ek_{p,N}^3.
\]

则平均能量和归一化发射度满足

\[
\boxed{
\frac{d\gamma}{dz}
=
\xi_Wk_{p,N}
-A_N\epsilon_n\gamma^{3/2},
}
\]

\[
\boxed{
\frac{d\epsilon_n}{dz}
=
-A_N\epsilon_n^2\gamma^{1/2}.
}
\]

第一式给出纵向加速减去辐射损失；第二式给出平均辐射阻尼。初值为

\[
\gamma(0)=\gamma_i,
\qquad
\epsilon_n(0)=\epsilon_{n,W,N}^{\rm inj}.
\]

级长 \(L_N\) 不能再直接使用无辐射结果，而应由目标条件

\[
\gamma(L_N)=\gamma_{D,N+1}^{\rm target}
\]

反求。如果对任何有限 \(L_N\) 都不能达到目标能量，则该级递推失败。

### 18.2 用 \(\gamma\) 代替 \(z\)

定义

\[
\mathcal R
\equiv
\frac{A_N\epsilon_n\gamma^{3/2}}
{\xi_Wk_{p,N}}.
\]

于是

\[
\frac{d\gamma}{dz}=\xi_Wk_{p,N}(1-\mathcal R).
\]

只要 \(\mathcal R<1\)，就可以用 \(\gamma\) 作自变量。由链式法则

\[
\frac{d\epsilon_n}{d\gamma}
=
\frac{d\epsilon_n/dz}{d\gamma/dz}
\]

得到

\[
\boxed{
\frac{d\epsilon_n}{d\gamma}
=
-\frac{\mathcal R}{1-\mathcal R}
\frac{\epsilon_n}{\gamma}.
}
\]

这条式子直接显示：当 \(\mathcal R\) 增大时，发射度阻尼增强。

因为在单级内 \(k_p\) 和 \(\xi_W\) 是常数，

\[
\mathcal R\propto\epsilon_n\gamma^{3/2}.
\]

所以

\[
\frac{d\ln\mathcal R}{d\ln\gamma}
=
\frac{d\ln\epsilon_n}{d\ln\gamma}+\frac32.
\]

代入上一式：

\[
\boxed{
\frac{d\mathcal R}{d\ln\gamma}
=
\mathcal R
\frac{\frac32-\frac52\mathcal R}
{1-\mathcal R}.
}
\]

令右端为零，得到稳定点

\[
\boxed{
\mathcal R_*=\frac35.
}
\]

因此在这个经典平均模型中，辐射阻尼会阻止 \(\mathcal R\) 无限增大，并使高能渐近状态趋向

\[
\boxed{
\mathcal R\longrightarrow\frac35,
\qquad
\frac{d\gamma}{dz}longrightarrow
\frac25\xi_Wk_p>0.
}
\]

所以加入阻尼后，一般不存在由经典平均 betatron 辐射单独造成的有限硬能量终点。辐射把有效梯度压低，而不是必然把净梯度压到零。

在渐近状态 \(\mathcal R=3/5\) 下，发射度满足

\[
\frac{d\ln\epsilon_n}{d\ln\gamma}
=
-\frac{\mathcal R}{1-\mathcal R}
=-\frac32,
\]

因此

\[
\boxed{
\epsilon_n\propto\gamma^{-3/2}.
}
\]

这恰好抵消辐射比中的 \(\gamma^{3/2}\) 增长。

### 18.3 级间密度跃升仍然会破坏原自相似递推

同一束从第 \(N\) 级进入第 \(N+1\) 级时，能量和发射度在理想匹配段中连续，但

\[
k_{p,N+1}=ak_{p,N}.
\]

由于

\[
\mathcal R\propto\epsilon_nk_p^2\gamma^{3/2},
\]

密度跃升使

\[
\boxed{
\mathcal R_{N+1}^{\rm in}
=a^2\mathcal R_N^{\rm out}
\frac{\xi_{W,N}}{\xi_{D,N+1}}.
}
\]

在前述基准例子中 \(a=2\)、\(\xi_W=\xi_D=1\)，所以

\[
\boxed{
\mathcal R_{N+1}^{\rm in}=4\mathcal R_N^{\rm out}.
}
\]

因此即使本级加速过程通过阻尼把 \(\mathcal R\) 压低，进入下一更高密度级时仍会突然放大四倍。这是当前级联比固定密度单级更困难的地方。

### 18.4 上限必须先定义

加入阻尼以后，“上限”至少有四种不同定义。

第一种是净加速上限：

\[
\boxed{
\min_{0\le z\le L_N}\frac{d\gamma}{dz}\le0.
}
\]

若级入口已经满足 \(\mathcal R\ge1\)，该束会先减速。严格来说，它仍可能在阻尼降低发射度后重新进入 \(\mathcal R<1\)，但会损失大量能量，已经不满足原级联能量递推。

第二种是效率上限。级内辐射能量为

\[
\Delta\gamma_{{\rm rad},N}
=
\int_0^{L_N}
A_N\epsilon_n(z)\gamma(z)^{3/2}\,dz.
\]

要求

\[
\boxed{
\frac{\Delta\gamma_{{\rm rad},N}}
{\Delta\gamma_{{\rm wake},N}}
<f_{\max}.
}
\]

第三种是原横向自相似上限。由积分得到的出口发射度应满足

\[
\boxed{
\left|
\frac{\epsilon_{n,N}^{\rm out}}
{\epsilon_{n,D,N+1}^{\rm req}}-1
\right|<\delta_\epsilon.
}
\]

若辐射把发射度阻尼得更低，虽然辐射减弱，但下一代 driver 已不再具有原来规定的 \(S_D\)。

第四种是束流品质上限，还需计算光子离散反冲产生的能散，并要求

\[
\boxed{
\frac{\sigma_\gamma}{\gamma}<\delta_{\gamma,\max},
\qquad
\chi_{\rm rms}\ll1
}
\]

；若 \(\chi\) 不再远小于 1，则必须把经典连续阻尼换成随机光子发射模型。

### 18.5 实际计算流程

对每一级 \(N\)：

1. 给定 \(n_{p,N}\)、\(R\)、\(\eta_E\)、\(\xi_D\)、\(\xi_W\)、级长或目标增益；
2. 由外部注入条件给定 \(\gamma_i\)、\(\epsilon_{n,W,N}^{\rm inj}\) 和匹配 Twiss 参数；
3. 数值积分 \(\gamma(z)\) 与 \(\epsilon_n(z)\) 的两条耦合方程；
4. 同时累计 \(\Delta\gamma_{\rm rad}\)，并检查 \(\mathcal R(z)\) 与 \(\chi(z)\)；
5. 把出口的 \(\gamma\)、\(\epsilon_n\) 和电荷作为下一代 driver 的真实输入；
6. 进行级间匹配并令 \(k_p\) 跳变到 \(k_{p,N+1}\)；
7. 首次违反净增益、效率、发射度自相似或能散容限的级数，就是所选判据下的上限。

因此真正要报告的不是单独一个“最高 GeV”，而应是

\[
\boxed{
E_{\max}
=
\min
\left(
E_{\rm gain},
E_{\rm efficiency},
E_{\rm similarity},
E_{\rm spread},
E_{\rm quantum}
\right).
}
\]

---

## 19. 已知级长比例时：单级精确隐式解与显含 \(N\) 的公式

### 19.1 级联缩放

为避免把 transformer ratio 与辐射比混淆，本节把 transformer ratio 记为 \(T\)，把辐射比记为 \(\rho\)。设

\[
k_{p,N}=k_{p,0}a^N,
\qquad
L_N=L_0b^N,
\qquad
a=\frac{T}{\eta_E}.
\]

若无辐射设计要求

\[
\Delta\gamma_{W,N}^{(0)}
=T^N\Delta\gamma_{W,0},
\]

而无量纲加速场 \(\xi_W\) 各级相同，则

\[
\Delta\gamma_{W,N}^{(0)}
=\xi_Wk_{p,N}L_N
=\xi_Wk_{p,0}L_0(ab)^N.
\]

所以必须有

\[
\boxed{
b=\frac{T}{a}=\eta_E.
}
\]

相应的无辐射出口能量为

\[
\boxed{
\Gamma_N^{(0)}
=\gamma_i+\Delta\gamma_{W,0}T^N,
\qquad
\Delta\gamma_{W,0}=\xi_Wk_{p,0}L_0.
}
\]

### 19.2 单级方程的精确降阶

在第 \(N\) 级内定义

\[
G_N\equiv\xi_Wk_{p,N},
\qquad
B_N\equiv\frac{\sqrt2}{3}r_ek_{p,N}^3.
\]

匹配圆束的经典平均方程为

\[
\frac{d\gamma}{dz}=G_N-B_N\epsilon_n\gamma^{3/2},
\]

\[
\frac{d\epsilon_n}{dz}=-B_N\epsilon_n^2\gamma^{1/2}.
\]

定义

\[
\boxed{
\rho\equiv
\frac{B_N\epsilon_n\gamma^{3/2}}{G_N}.
}
\]

则

\[
\frac{d\gamma}{dz}=G_N(1-\rho).
\]

消去 \(z\) 后得到

\[
\frac{d\ln\epsilon_n}{d\ln\gamma}
=-\frac{\rho}{1-\rho},
\]

以及

\[
\boxed{
\frac{d\rho}{d\ln\gamma}
=
\rho\frac{3-5\rho}{2(1-\rho)}.
}
\]

变量分离：

\[
\frac{2(1-\rho)}{\rho(3-5\rho)}d\rho
=d\ln\gamma.
\]

左边可拆成

\[
\frac{2(1-\rho)}{\rho(3-5\rho)}
=\frac{2}{3\rho}
+\frac{4}{3(3-5\rho)}.
\]

从级入口 \((\gamma_i,\epsilon_{i,N},\rho_{i,N})\) 积分到任意位置，得到精确关系

\[
\boxed{
\frac{\gamma}{\gamma_i}
=
\left(\frac{\rho}{\rho_{i,N}}\right)^{2/3}
\left|
\frac{3-5\rho_{i,N}}
{3-5\rho}
\right|^{4/15}.
}
\]

再由 \(\rho\propto\epsilon_n\gamma^{3/2}\)，得到

\[
\boxed{
\frac{\epsilon_n}{\epsilon_{i,N}}
=
\left|
\frac{3-5\rho}
{3-5\rho_{i,N}}
\right|^{2/5}.
}
\]

因此 \(\gamma\) 与 \(\epsilon_n\) 的关系确实有精确解析表达式，但它以 \(\rho\) 为参数。

### 19.3 长度关系

由上一节的精确关系

\[
\frac{d\ln\gamma}{d\rho}
=\frac{2(1-\rho)}{\rho(3-5\rho)}
\]

以及

\[
\frac{d\gamma}{dz}=G_N(1-\rho),
\]

可得

\[
\frac{dz}{d\rho}
=\frac{2\gamma(\rho)}
{G_N\rho(3-5\rho)}.
\]

所以出口辐射比 \(\rho_{f,N}\) 由下面一维方程唯一决定：

\[
\boxed{
\frac{G_NL_N}{\gamma_i}
=
2\int_{\rho_{i,N}}^{\rho_{f,N}}
\frac{
\left(\dfrac{\rho}{\rho_{i,N}}\right)^{2/3}
\left|
\dfrac{3-5\rho_{i,N}}{3-5\rho}
\right|^{4/15}
}
{\rho(3-5\rho)}\,d\rho.
}
\]

这个积分一般不能化成有限个幂函数、指数函数和对数函数。因此完整解是“精确解析的参数解”，但一般不存在只用初等函数写成的 \(\gamma(z)\)。每一级只需求一个未知数 \(\rho_{f,N}\)，不需要直接同时积分两条微分方程。

求出 \(\rho_{f,N}\) 后，出口结果为

\[
\boxed{
\gamma_{f,N}
=\gamma_i
\left(\frac{\rho_{f,N}}{\rho_{i,N}}\right)^{2/3}
\left|
\frac{3-5\rho_{i,N}}
{3-5\rho_{f,N}}
\right|^{4/15},
}
\]

\[
\boxed{
\epsilon_{f,N}
=\epsilon_{i,N}
\left|
\frac{3-5\rho_{f,N}}
{3-5\rho_{i,N}}
\right|^{2/5}.
}
\]

### 19.4 把所有系数显式写成 \(N\)

入口辐射比为

\[
\rho_{i,N}
=\frac{\sqrt2}{3\xi_W}
r_e\epsilon_{i,N}k_{p,N}^2\gamma_i^{3/2}.
\]

因此

\[
\boxed{
\rho_{i,N}
=\frac{\sqrt2}{3\xi_W}
r_e\epsilon_{i,N}k_{p,0}^2a^{2N}\gamma_i^{3/2}.
}
\]

无量纲级长为

\[
\frac{G_NL_N}{\gamma_i}
=\frac{\xi_Wk_{p,0}L_0}{\gamma_i}(ab)^N.
\]

所以

\[
\boxed{
\Lambda_N
\equiv\frac{G_NL_N}{\gamma_i}
=\Lambda_0(ab)^N,
\qquad
\Lambda_0=\frac{\xi_Wk_{p,0}L_0}{\gamma_i}.
}
\]

若级长比例正好满足无辐射级联要求 \(b=T/a\)，则

\[
\boxed{
\Lambda_N=\Lambda_0T^N.
}
\]

如果仍采用“下一代 driver 保持 \(S_D\)”所要求的注入发射度

\[
\epsilon_{i,N}
=
\frac{S_D^2}{\sqrt2}
\frac{\sqrt{\Gamma_N^{(0)}}}
{k_{p,0}a^{N+1}},
\]

则入口辐射比变成完全显含 \(N\) 的

\[
\boxed{
\rho_{i,N}
=
\frac{r_eS_D^2k_{p,0}}
{3\xi_Wa}
a^N\gamma_i^{3/2}
\sqrt{gamma_i+\Delta\gamma_{W,0}T^N}.
}
\]

因此每一级的精确结果可以写成

\[
\boxed{
\rho_{f,N}
=F^{-1}
\left[
\Lambda_0T^N;
\rho_{i,N}
\right],
}
\]

其中 \(F^{-1}\) 表示对本节长度积分作一维反求。然后把 \(\rho_{f,N}\) 代入上面的 \(\gamma_{f,N}\) 和 \(\epsilon_{f,N}\) 即可。这已经把所有级数依赖明确写出；剩下的只是每一级一个一维数值反求。

### 19.5 弱辐射区的完全显式近似

如果整级都有

\[
\rho\ll1,
\]

则可先使用无辐射轨道

\[
\gamma^{(0)}(z)=\gamma_i+G_Nz.
\]

出口无辐射能量为

\[
\Gamma_N^{(0)}
=\gamma_i+G_NL_N
=\gamma_i+\xi_Wk_{p,0}L_0(ab)^N.
\]

在 \(b=T/a\) 时，

\[
\Gamma_N^{(0)}
=\gamma_i+\Delta\gamma_{W,0}T^N.
\]

把无辐射轨道代入发射度方程，可以直接积分：

\[
\boxed{
\epsilon_{f,N}
\simeq
\left[
\frac1{\epsilon_{i,N}}
+
\frac{2\sqrt2}{9\xi_W}
r_ek_{p,0}^2a^{2N}
\left(
[\Gamma_N^{(0)}]^{3/2}-\gamma_i^{3/2}
\right)
\right]^{-1}.
}
\]

若在能量损失项中取最低阶 \(\epsilon_n\simeq\epsilon_{i,N}\)，则

\[
\boxed{
\gamma_{f,N}
\simeq
\Gamma_N^{(0)}
-
\frac{2\sqrt2}{15\xi_W}
r_e\epsilon_{i,N}k_{p,0}^2a^{2N}
\left(
[\Gamma_N^{(0)}]^{5/2}-\gamma_i^{5/2}
\right).
}
\]

这两条就是不需要积分、不需要反求、直接显含 \(N\) 的公式。它们只在辐射仍是小修正时可信；进入强阻尼区后必须改用上一节的精确参数解。

### 19.6 driver 减速段

driver 的纵向方程符号不同：

\[
\frac{d\gamma_D}{dz}
=-G_{D,N}-B_N\epsilon_{n,D}\gamma_D^{3/2}.
\]

定义

\[
\rho_D
=\frac{B_N\epsilon_{n,D}\gamma_D^{3/2}}
{G_{D,N}},
\]

则

\[
\frac{d\gamma_D}{dz}=-G_{D,N}(1+\rho_D).
\]

同样消去 \(z\)，得到

\[
\boxed{
\frac{\gamma_D}{\gamma_{D,i}}
=
\left(\frac{\rho_D}{\rho_{D,i}}\right)^{2/3}
\left(
\frac{3+5\rho_{D,i}}
{3+5\rho_D}
\right)^{4/15},
}
\]

\[
\boxed{
\frac{\epsilon_{n,D}}{\epsilon_{n,D,i}}
=
\left(
\frac{3+5\rho_D}
{3+5\rho_{D,i}}
\right)^{2/5}.
}
\]

再用对应的长度积分确定 \(\rho_{D,f,N}\)，即可得到第 \(N\) 级 driver 实际送入尾场的能量和直接辐射掉的能量。因此，witness 加速段和 driver 减速段都可以按同样方式逐级求解。

---

## 最终总结

《优先保证driver的横向自相似性.md》证明了：通过逐级选择新注入 witness 的发射度，并在级间改变 Twiss 参数，可以让下一代 driver 保持固定的无量纲匹配束斑 \(S_D\)。这项结论本身成立，但它建立在忽略辐射的横向动力学上。

加入最理想的匹配 betatron 辐射以后，driver 满足

\[
\boxed{
\mathcal R_{D,N}
=
\frac{r_eS_D^2}{3\xi_D}
k_{p,N}\gamma_{D,N}^2,
}
\]

witness 在本级出口满足

\[
\boxed{
\mathcal R_{W,N}^{\rm out}
=
\frac{r_eS_D^2}{3\xi_Wa}
k_{p,N}\gamma_{D,N+1}^2.
}
\]

当前级联又有

\[
k_{p,N}\propto a^N,
\qquad
\gamma_{D,N}\propto R^{N-1},
\]

所以二者都按大约

\[
\boxed{
\mathcal R_N\propto a^NR^{2N}
}
\]

指数恶化。

因此最终答案是：

\[
\boxed{
\begin{gathered}
\text{有。对当前“逐级提高 }k_p\text{、逐级提高 driver 能量、保持 }S_D\text{”的机制，}\\
\text{仅理想匹配束的 betatron 辐射就足以在有限级数造成效率上限和净加速上限。}
\end{gathered}
}
\]

但它是当前缩放规律下的条件上限，不是 PWFA 的绝对基本上限。真正需要改变的不是“是否匹配”本身，而是高能级仍让 \(k_p\) 指数上升这一缩放；否则发射度逐级降低也无法抵消 \(k_p\gamma^2\) 的增长。

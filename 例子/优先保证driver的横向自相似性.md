只要允许每一级外部注入的 witness 具有不同的归一化发射度，就可以让所有 driver 的

\[
\boxed{S_{r,D,N}\equiv k_{p,N}\sigma_{r,D,N}}
\]

保持同一个常数 \(S_D\)。

但这需要两个条件：

1. 第 \(N\) 级 witness 的归一化发射度必须按特定公式设置；
2. witness 加速后进入下一极时，还需要调整 Twiss 参数，使其物理束斑匹配下一极。

下面推导。

---

## 1. 基本关系

设

\[
a=\frac{\mathrm{TR}}{\eta},
\]

则

\[
k_{p,N}=k_{p,0}a^N.
\]

每级注入 witness 的能量固定为

\[
\gamma_{i,W,N}=\gamma_i.
\]

第 \(N+1\) 代 driver 的能量为

\[
\gamma_{D,N+1}
=
\gamma_i+
\mathrm{TR}^{N}\Delta\gamma_{W,0},
\]

暂时忽略 chicane 的平均能量损失。

离子柱中的匹配关系为

\[
\sigma_r^2
=
\frac{\sqrt2\,\epsilon_n}
{k_p\sqrt{\gamma}},
\]

其中 \(\epsilon_n\) 是归一化发射度。

定义

\[
S_r=k_p\sigma_r,
\]

则

\[
\boxed{
S_r^2
=
\sqrt2\,
\frac{k_p\epsilon_n}{\sqrt{\gamma}}.
}
\]

---

## 2. 让 driver 的 \(S_r\) 保持恒定

要求所有 driver 满足

\[
\boxed{
S_{r,D,N}=S_D.
}
\]

因此第 \(N+1\) 代 driver 所需归一化发射度为

\[
S_D^2
=
\sqrt2\,
\frac{k_{p,N+1}\epsilon_{n,D,N+1}}
{\sqrt{\gamma_{D,N+1}}}.
\]

解出

\[
\boxed{
\epsilon_{n,D,N+1}^{\rm req}
=
\frac{S_D^2}{\sqrt2}
\frac{\sqrt{\gamma_{D,N+1}}}
{k_{p,N+1}}.
}
\]

而第 \(N\) 级 witness 加速后成为第 \(N+1\) 代 driver。若忽略辐射和非线性引起的发射度增长，则

\[
\epsilon_{n,W,N}
=
\epsilon_{n,D,N+1}.
\]

所以第 \(N\) 级外部 witness 必须提供

\[
\boxed{
\epsilon_{n,W,N}
=
\frac{S_D^2}{\sqrt2}
\frac{
\sqrt{
\gamma_i+\mathrm{TR}^{N}\Delta\gamma_{W,0}
}
}{
k_{p,0}a^{N+1}
}.
}
\]

这就是要找的注入 witness 发射度要求。

---

## 3. 它的级数缩放

将

\[
\gamma_{D,N+1}
=
\gamma_i+\mathrm{TR}^{N}\Delta\gamma_{W,0}
\]

代入：

\[
\boxed{
\epsilon_{n,W,N}
=
\frac{S_D^2}{\sqrt2\,k_{p,0}}
\frac{
\sqrt{
\gamma_i+\mathrm{TR}^{N}\Delta\gamma_{W,0}
}
}{
a^{N+1}
}.
}
\]

在高能级极限

\[
\mathrm{TR}^{N}\Delta\gamma_{W,0}\gg\gamma_i
\]

下，

\[
\gamma_{D,N+1}
\simeq
\mathrm{TR}^{N}\Delta\gamma_{W,0},
\]

因此

\[
\epsilon_{n,W,N}
\propto
\frac{\mathrm{TR}^{N/2}}{a^{N+1}}.
\]

忽略与 \(N\) 无关的常数：

\[
\boxed{
\epsilon_{n,W,N}
\propto
\left(
\frac{\sqrt{\mathrm{TR}}}{a}
\right)^N
=
\left(
\frac{\eta}{\sqrt{\mathrm{TR}}}
\right)^N.
}
\]

所以如果

\[
\eta<\sqrt{\mathrm{TR}},
\]

则所需 witness 发射度逐级减小。

---

## 4. witness 的横向无量纲尺寸会怎样变化

witness 注入能量固定为 \(\gamma_i\)，其注入发射度是上面规定的 \(\epsilon_{n,W,N}\)。因此它在第 \(N\) 级等离子体中的匹配无量纲束斑为

\[
S_{r,W,N}^2
=
\sqrt2\,
\frac{k_{p,N}\epsilon_{n,W,N}}
{\sqrt{\gamma_i}}.
\]

代入 \(\epsilon_{n,W,N}\)：

\[
\begin{aligned}
S_{r,W,N}^2
&=
\sqrt2
\frac{k_{p,N}}{\sqrt{\gamma_i}}
\left[
\frac{S_D^2}{\sqrt2}
\frac{\sqrt{\gamma_{D,N+1}}}
{k_{p,N+1}}
\right]\\
&=
S_D^2
\frac{k_{p,N}}{k_{p,N+1}}
\sqrt{
\frac{\gamma_{D,N+1}}{\gamma_i}
}.
\end{aligned}
\]

由于

\[
k_{p,N+1}=ak_{p,N},
\]

所以

\[
\boxed{
S_{r,W,N}^2
=
\frac{S_D^2}{a}
\sqrt{
\frac{\gamma_{D,N+1}}{\gamma_i}
}
}
\]

或

\[
\boxed{
S_{r,W,N}
=
\frac{S_D}{\sqrt a}
\left(
\frac{\gamma_{D,N+1}}{\gamma_i}
\right)^{1/4}.
}
\]

因为 \(\gamma_{D,N+1}\) 随 \(N\) 增大，所以

\[
\boxed{
S_{r,W,N}\text{ 会逐级增大。}
}
\]

这正是允许放宽 witness 横向尺寸后得到的结果。

因此：

\[
\boxed{
\text{driver 的 }S_r\text{ 可以保持恒定，但 witness 的 }S_r\text{ 必须逐级变化。}
}
\]

---

## 5. witness 的物理束斑

witness 注入物理束斑为

\[
\sigma_{r,W,N}
=
\frac{S_{r,W,N}}{k_{p,N}}.
\]

代入上式：

\[
\boxed{
\sigma_{r,W,N}
=
\frac{S_D}{\sqrt a\,k_{p,N}}
\left(
\frac{\gamma_{D,N+1}}{\gamma_i}
\right)^{1/4}.
}
\]

由于

\[
k_{p,N}=k_{p,0}a^N,
\]

所以

\[
\boxed{
\sigma_{r,W,N}
=
\frac{S_D}{\sqrt a\,k_{p,0}}
a^{-N}
\left(
\frac{\gamma_{D,N+1}}{\gamma_i}
\right)^{1/4}.
}
\]

高能级近似下：

\[
\gamma_{D,N+1}\propto\mathrm{TR}^{N},
\]

于是

\[
\boxed{
\sigma_{r,W,N}
\propto
a^{-N}\mathrm{TR}^{N/4}
=
\left(
\frac{\mathrm{TR}^{1/4}}{a}
\right)^N.
}
\]

所以虽然 witness 的无量纲束斑增大，但它的物理束斑通常仍然减小，因为 \(k_p^{-1}\) 缩小得更快。

---

## 6. witness 出口如何成为下一代 driver

第 \(N\) 级 witness 加速到能量

\[
\gamma_{D,N+1}.
\]

它的归一化发射度仍是

\[
\epsilon_{n,W,N}
=
\epsilon_{n,D,N+1}.
\]

在第 \(N\) 级等离子体中，witness 出口处的无量纲束斑为

\[
S_{r,W,N}^{\rm exit\,2}
=
\sqrt2
\frac{k_{p,N}\epsilon_{n,W,N}}
{\sqrt{\gamma_{D,N+1}}}.
\]

代入所选发射度：

\[
\begin{aligned}
S_{r,W,N}^{\rm exit\,2}
&=
\sqrt2
\frac{k_{p,N}}{\sqrt{\gamma_{D,N+1}}}
\frac{S_D^2}{\sqrt2}
\frac{\sqrt{\gamma_{D,N+1}}}{k_{p,N+1}}\\
&=
S_D^2
\frac{k_{p,N}}{k_{p,N+1}}\\
&=
\frac{S_D^2}{a}.
\end{aligned}
\]

因此

\[
\boxed{
S_{r,W,N}^{\rm exit}
=
\frac{S_D}{\sqrt a}.
}
\]

下一极的等离子体波数是

\[
k_{p,N+1}=ak_{p,N}.
\]

如果物理束斑不变，新的无量纲束斑会变为

\[
k_{p,N+1}\sigma_{r,W,N}^{\rm exit}
=
aS_{r,W,N}^{\rm exit}
=
\sqrt a\,S_D.
\]

这不是目标 \(S_D\)。因此还需要一个横向匹配段，把物理束斑缩小为

\[
\boxed{
\sigma_{r,D,N+1}
=
\frac1{\sqrt a}
\sigma_{r,W,N}^{\rm exit}.
}
\]

这一步不改变归一化发射度，只改变 Twiss 参数和束斑。

因此必须区分：

- 调整 witness 发射度：保证它具有下一代 driver 所需的发射度；
- 级间横向匹配：把束斑和 Twiss 参数调到下一极匹配状态。

两者缺一不可。

---

## 7. driver 的密度与 witness 的密度关系

若 driver 和 witness 的纵向无量纲形状固定，定义

\[
S_{z,D}=k_{p,N}\sigma_{z,D,N},
\qquad
S_{z,W}=k_{p,N}\sigma_{z,W,N},
\]

以及相对峰值密度

\[
\nu_D=\frac{n_{b,D}}{n_{p,N}},
\qquad
\nu_W=\frac{n_{b,W}}{n_{p,N}}.
\]

电荷满足

\[
Q\propto
\frac{\nu S_r^2S_z}{k_p}.
\]

因此

\[
\frac{Q_{W,N}}{Q_{D,N}}
=
\frac{
\nu_{W,N}S_{r,W,N}^2S_{z,W}
}{
\nu_{D,N}S_D^2S_{z,D}
}.
\]

电荷效率又要求

\[
\frac{Q_{W,N}}{Q_{D,N}}=\frac1a.
\]

所以

\[
\boxed{
\frac{
\nu_{W,N}S_{r,W,N}^2S_{z,W}
}{
\nu_{D,N}S_D^2S_{z,D}
}
=
\frac1a.
}
\]

由于

\[
S_{r,W,N}^2
=
\frac{S_D^2}{a}
\sqrt{\frac{\gamma_{D,N+1}}{\gamma_i}},
\]

可以进一步得到

\[
\boxed{
\frac{\nu_{W,N}}{\nu_{D,N}}
=
\frac{S_{z,D}}{S_{z,W}}
\sqrt{
\frac{\gamma_i}{\gamma_{D,N+1}}
}.
}
\]

如果还要求

\[
S_{z,W}=S_{z,D},
\]

则

\[
\boxed{
\frac{\nu_{W,N}}{\nu_{D,N}}
=
\sqrt{
\frac{\gamma_i}{\gamma_{D,N+1}}
}.
}
\]

也就是说，witness 的相对峰值密度需要随 driver 能量升高而降低。

这不是任意选择，而是由三件事共同决定的：

\[
\text{电荷比}
+\text{witness 横向尺寸}
+\text{纵向自相似}.
\]

---

## 8. 最终答案

在当前设定下：

- 每一级 witness 注入能量相同；
- witness 的发射度可以逐级调整；
- driver 要求保持固定的 \(S_{r,D}=k_p\sigma_{r,D}\)；
- witness 的横向 \(S_r\) 不要求固定；

那么答案是：

\[
\boxed{\text{可以让 driver 的 }S_r\text{ 保持恒定。}}
\]

第 \(N\) 级 witness 必须提供的归一化发射度是

\[
\boxed{
\epsilon_{n,W,N}
=
\frac{S_D^2}{\sqrt2}
\frac{
\sqrt{
\gamma_i+\mathrm{TR}^{N}\Delta\gamma_{W,0}
}
}{
k_{p,0}a^{N+1}
}.
}
\]

其注入横向无量纲尺寸为

\[
\boxed{
S_{r,W,N}
=
\frac{S_D}{\sqrt a}
\left[
\frac{
\gamma_i+\mathrm{TR}^{N}\Delta\gamma_{W,0}
}{
\gamma_i
}
\right]^{1/4}.
}
\]

因此：

\[
\boxed{
S_{r,D,N}=S_D=\text{常数},
}
\]

但

\[
\boxed{
S_{r,W,N}\text{ 随级数增大而增大。}
}
\]

同时必须满足：

\[
\boxed{
Q_{W,N}=\frac{\eta}{\mathrm{TR}}Q_{D,N},
}
\]

\[
\boxed{
Q_{D,N+1}=Q_{W,N},
}
\]

\[
\boxed{
\epsilon_{n,D,N+1}
=
\epsilon_{n,W,N},
}
\]

以及级间横向匹配：

\[
\boxed{
\sigma_{r,D,N+1}
=
\frac1{\sqrt a}
\sigma_{r,W,N}^{\rm exit}.
}
\]

所以并不是完全不能实现，而是需要放弃 witness 横向尺寸的严格自相似，把它作为逐级变化的设计变量；driver 的横向无量纲束斑则可以通过逐级选择 witness 发射度来保持恒定。
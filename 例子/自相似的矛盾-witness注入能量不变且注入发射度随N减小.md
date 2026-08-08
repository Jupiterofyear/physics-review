这次编号和物理过程应当固定为

\[
\boxed{
(D_N,W_N)\ \text{进入第 }N\text{ 级}
}
\]

第 \(N\) 级结束后：

\[
D_N\ \text{被弃置},\qquad
W_N^{\rm out}\longrightarrow D_{N+1},
\]

然后外部重新注入低能量的 \(W_{N+1}\)。

因此过程是

\[
(D_0,W_0)\rightarrow D_1=W_0^{\rm out},
\]

\[
(D_1,W_1)\rightarrow D_2=W_1^{\rm out},
\]

依此类推。所有外部 witness 的注入能量相同：

\[
\boxed{\gamma_{i,W,N}=\gamma_{i,W}}.
\]

在这个设定下，结论是：

\[
\boxed{
\text{纵向、电荷、密度和无量纲发射度可以自相似；}
}
\]

但

\[
\boxed{
\text{driver 与 witness 不能同时保持严格的“横向匹配束斑自相似”。}
}
\]

下面完整推导这种不兼容来自哪里，以及仍然可以保持哪些关系。

---

# 1. 能量递推关系

记第 \(N\) 级 witness 获得的能量为

\[
\Delta\gamma_{W,N}.
\]

设其按 transformer ratio \(R\equiv\mathrm{TR}\) 增长：

\[
\boxed{
\Delta\gamma_{W,N}
=
R^N\Delta\gamma_{W,0}.
}
\]

那么 \(W_N\) 出口能量为

\[
\gamma_{W,N}^{\rm out}
=
\gamma_{i,W}
+
R^N\Delta\gamma_{W,0}.
\]

因为它成为下一代 driver：

\[
W_N^{\rm out}=D_{N+1},
\]

所以

\[
\boxed{
\gamma_{D,N+1}
=
\gamma_{i,W}
+
R^N\Delta\gamma_{W,0}
}
\]

以及对于 \(N\ge1\)：

\[
\boxed{
\gamma_{D,N}
=
\gamma_{i,W}
+
R^{N-1}\Delta\gamma_{W,0}.
}
\]

所以 \(\gamma_{D,N}\) 确实不是自由参数。

若 chicane 平均能量损失为 \(u_N\)，则

\[
\boxed{
\gamma_{D,N+1}
=
\gamma_{i,W}
+
R^N\Delta\gamma_{W,0}
-u_N.
}
\]

暂时忽略这个小量。

---

# 2. driver 在第 \(N\) 级需要损失多少能量

Transformer ratio 定义为

\[
R=
\frac{\Delta\gamma_{W,N}}
{\Delta\gamma_{D,N}},
\]

所以

\[
\Delta\gamma_{D,N}
=
\frac{\Delta\gamma_{W,N}}{R}
=
R^{N-1}\Delta\gamma_{W,0}.
\]

对 \(N\ge1\)，

\[
\gamma_{D,N}
=
\gamma_{i,W}
+
R^{N-1}\Delta\gamma_{W,0},
\]

因此

\[
\boxed{
\Delta\gamma_{D,N}
=
\gamma_{D,N}-\gamma_{i,W}.
}
\]

也就是说，第 \(N\) 代 driver 把它在上一极获得的能量全部转移出去，最后剩余大约

\[
\gamma_{D,N}^{\rm out}=\gamma_{i,W}.
\]

然后这束 driver 被弃置。

第零级的 \(D_0\) 是外部给定的启动束。若希望它也服从同样的能量模式，应选择

\[
\boxed{
\gamma_{D,0}
=
\gamma_{i,W}
+
\frac{\Delta\gamma_{W,0}}{R}.
}
\]

如果 \(D_0\) 被真正减速到接近零，则它是一个特殊的启动级，不能和后续 \(D_N\) 在能量方面严格自相似。

---

# 3. 电荷与密度缩放

定义总能量传递效率

\[
\eta
=
\frac{
Q_{W,N}\Delta\gamma_{W,N}
}{
Q_{D,N}\Delta\gamma_{D,N}
}.
\]

使用

\[
\Delta\gamma_{W,N}
=
R\Delta\gamma_{D,N},
\]

得到

\[
\eta
=
R\frac{Q_{W,N}}{Q_{D,N}}.
\]

所以

\[
\boxed{
\frac{Q_{W,N}}{Q_{D,N}}
=
\frac{\eta}{R}
\equiv\frac1a,
\qquad
a\equiv\frac{R}{\eta}.
}
\]

由于

\[
W_N^{\rm out}=D_{N+1},
\]

且忽略粒子损失：

\[
Q_{D,N+1}=Q_{W,N}.
\]

所以

\[
\boxed{
Q_{D,N+1}=\frac1aQ_{D,N}.
}
\]

递推得到

\[
\boxed{
Q_{D,N}=Q_{D,0}a^{-N}
}
\]

以及

\[
\boxed{
Q_{W,N}
=
Q_{D,0}a^{-(N+1)}.
}
\]

如果 driver 的无量纲电荷保持不变：

\[
k_{p,N}Q_{D,N}=\text{常数},
\]

则

\[
\boxed{
k_{p,N}=k_{p,0}a^N
}
\]

和

\[
\boxed{
n_{p,N}=n_{p,0}a^{2N}.
}
\]

所以这一部分完全闭合：

\[
\boxed{
\begin{aligned}
Q_{D,N}&=Q_{D,0}a^{-N},\\
Q_{W,N}&=\frac1aQ_{D,N},\\
k_{p,N}&=k_{p,0}a^N,\\
n_{p,N}&=n_{p,0}a^{2N}.
\end{aligned}
}
\]

---

# 4. driver 与 witness 的纵向参数关系

分别定义固定的无量纲纵向长度

\[
S_{z,D}\equiv k_{p,N}\sigma_{z,D,N},
\]

\[
S_{z,W}\equiv k_{p,N}\sigma_{z,W,N}.
\]

如果 driver 族和 witness 族分别纵向自相似，则

\[
\boxed{
\sigma_{z,D,N}
=
\frac{S_{z,D}}{k_{p,0}a^N}
}
\]

和

\[
\boxed{
\sigma_{z,W,N}
=
\frac{S_{z,W}}{k_{p,0}a^N}.
}
\]

同一级 driver 与 witness 的电荷关系要求

\[
\frac{Q_{W,N}}{Q_{D,N}}=\frac1a.
\]

若定义峰值相对密度

\[
\nu_D=\frac{n_{b,D}}{n_p},
\qquad
\nu_W=\frac{n_{b,W}}{n_p},
\]

对于相同类型的三维分布，有

\[
Q\propto
\frac{\nu S_r^2S_z}{k_p}.
\]

所以同一级必须满足

\[
\boxed{
\frac{
\nu_WS_{r,W}^2S_{z,W}
}{
\nu_DS_{r,D}^2S_{z,D}
}
=
\frac1a.
}
\]

如果 driver 与 witness 的纵横形状不同，应在分子、分母中分别乘上固定的形状积分系数。

这就是 driver 和 witness 的密度、束长、束斑不能随意独立设置的关系。

---

# 5. 无量纲归一化发射度确实可以分别不变

定义相对于当地等离子体尺度的无量纲归一化发射度

\[
\boxed{
\widehat\epsilon_n
\equiv
k_p\epsilon_n.
}
\]

## Witness 族

所有 witness 的注入能量相同，并假设其无量纲注入束斑相同：

\[
\gamma_{i,W,N}=\gamma_{i,W},
\qquad
S_{r,W}=k_{p,N}\sigma_{r,W,N}=\text{常数}.
\]

离子柱中的匹配束斑为

\[
\sigma_r^2
=
\frac{\sqrt2\,\epsilon_n}
{k_p\sqrt\gamma}.
\]

所以

\[
S_r^2
=
\sqrt2
\frac{k_p\epsilon_n}{\sqrt\gamma}
=
\sqrt2
\frac{\widehat\epsilon_n}{\sqrt\gamma}.
\]

对于 witness：

\[
\boxed{
\widehat\epsilon_{n,W}
=
\frac{S_{r,W}^2}{\sqrt2}
\sqrt{\gamma_{i,W}}.
}
\]

因为 \(S_{r,W}\) 和 \(\gamma_{i,W}\) 都不变，所以

\[
\boxed{
\widehat\epsilon_{n,W}
=
k_{p,N}\epsilon_{n,W,N}
=\text{常数}.
}
\]

因此

\[
\boxed{
\epsilon_{n,W,N}
=
\frac{\widehat\epsilon_{n,W}}{k_{p,N}}
=
\epsilon_{n,W,0}a^{-N}.
}
\]

所以你的理解正确：有量纲的 \(\epsilon_n\) 逐级改变，但等离子体无量纲发射度 \(k_p\epsilon_n\) 不变。

---

# 6. Handoff 给出的 driver—witness 发射度关系

理想加速和线性级间传输不改变归一化发射度，因此

\[
\epsilon_{n,D,N+1}
=
\epsilon_{n,W,N}.
\]

乘以 \(k_{p,N+1}\)：

\[
k_{p,N+1}\epsilon_{n,D,N+1}
=
k_{p,N+1}\epsilon_{n,W,N}.
\]

由于

\[
k_{p,N+1}=ak_{p,N},
\]

得到

\[
\boxed{
\widehat\epsilon_{n,D}
=
a\widehat\epsilon_{n,W}.
}
\]

因此：

\[
\boxed{
\begin{aligned}
\widehat\epsilon_{n,W}
&=k_{p,N}\epsilon_{n,W,N}
=\text{常数},\\
\widehat\epsilon_{n,D}
&=k_{p,N}\epsilon_{n,D,N}
=a\widehat\epsilon_{n,W}
=\text{常数}.
\end{aligned}
}
\]

所以从纯粹的无量纲相空间发射度来看，driver 族和 witness 族确实可以分别自相似，并且它们之间的固定关系是

\[
\boxed{
\widehat\epsilon_{n,D}
=
a\widehat\epsilon_{n,W}.
}
\]

这部分没有矛盾。

---

# 7. 矛盾发生在“匹配后的无量纲束斑”

对 witness，因为注入能量固定：

\[
S_{r,W}^2
=
\sqrt2
\frac{\widehat\epsilon_{n,W}}
{\sqrt{\gamma_{i,W}}}
\]

确实是常数。

但对 driver：

\[
S_{r,D,N}^2
=
\sqrt2
\frac{\widehat\epsilon_{n,D}}
{\sqrt{\gamma_{D,N}}}.
\]

利用

\[
\widehat\epsilon_{n,D}
=
a\widehat\epsilon_{n,W}
\]

以及

\[
S_{r,W}^2
=
\sqrt2
\frac{\widehat\epsilon_{n,W}}
{\sqrt{\gamma_{i,W}}},
\]

得到

\[
\boxed{
S_{r,D,N}^2
=
aS_{r,W}^2
\sqrt{
\frac{\gamma_{i,W}}
{\gamma_{D,N}}
}.
}
\]

所以

\[
\boxed{
S_{r,D,N}
=
\sqrt a\,S_{r,W}
\left(
\frac{\gamma_{i,W}}
{\gamma_{D,N}}
\right)^{1/4}.
}
\]

代入真实 driver 能量

\[
\gamma_{D,N}
=
\gamma_{i,W}
+
R^{N-1}\Delta\gamma_{W,0},
\]

得到

\[
\boxed{
S_{r,D,N}
=
\sqrt a\,S_{r,W}
\left[
\frac{\gamma_{i,W}}
{
\gamma_{i,W}
+
R^{N-1}\Delta\gamma_{W,0}
}
\right]^{1/4}.
}
\]

它随 \(N\) 变化。因此 driver 的匹配无量纲束斑不是常数。

高级数时，

\[
\gamma_{D,N}
\simeq R^{N-1}\Delta\gamma_{W,0},
\]

所以

\[
\boxed{
S_{r,D,N}\propto R^{-(N-1)/4}.
}
\]

这就是严格双族横向自相似失败的根本原因。

---

# 8. 为什么匹配段不能消除这个矛盾

级间光学可以改变 Twiss 参数和物理束斑，但不能改变归一化发射度：

\[
\epsilon_{n,D,N+1}
=
\epsilon_{n,W,N}.
\]

如果强行要求 driver 的无量纲匹配束斑为固定值 \(S_{r,D}\)，它所需的发射度应为

\[
\epsilon_{n,D,N}^{\rm req}
=
\frac{S_{r,D}^2}{\sqrt2}
\frac{\sqrt{\gamma_{D,N}}}{k_{p,N}}.
\]

因此所需无量纲发射度为

\[
\boxed{
\widehat\epsilon_{n,D,N}^{\rm req}
=
\frac{S_{r,D}^2}{\sqrt2}
\sqrt{\gamma_{D,N}}.
}
\]

它随 \(\sqrt{\gamma_{D,N}}\) 增长。

但 handoff 实际给出

\[
\widehat\epsilon_{n,D}
=
a\widehat\epsilon_{n,W}
=\text{常数}.
\]

两者只有在某一个特定级数 \(N_*\) 可以相等。要让它们对所有 \(N\) 相等，必须有

\[
\gamma_{D,N}=\text{常数},
\]

这显然与能量增长设定矛盾。

如果强行把束斑调成固定的 \(S_{r,D}/k_{p,N}\)，driver 就不是等离子体中的匹配束，会发生包络振荡。因此普通线性匹配段不能同时解决：

\[
\text{固定 }S_{r,D},
\qquad
\text{固定 }\widehat\epsilon_{n,D},
\qquad
\text{增长的 }\gamma_{D,N}.
\]

---

# 9. 这意味着哪些自相似可以成立

## 可以严格成立

### 电荷

\[
\boxed{
Q_{W,N}=\frac1aQ_{D,N},
\qquad
Q_{D,N+1}=Q_{W,N}.
}
\]

### 等离子体密度

\[
\boxed{
k_{p,N}=k_{p,0}a^N,
\qquad
n_{p,N}=n_{p,0}a^{2N}.
}
\]

### 纵向尺寸

\[
\boxed{
k_{p,N}\sigma_{z,D,N}=S_{z,D},
\qquad
k_{p,N}\sigma_{z,W,N}=S_{z,W}.
}
\]

### 相对密度分布

\[
\boxed{
\frac{n_{b,D,N}}{n_{p,N}}
=
\widehat n_D,
\qquad
\frac{n_{b,W,N}}{n_{p,N}}
=
\widehat n_W.
}
\]

### 无量纲归一化发射度

\[
\boxed{
\widehat\epsilon_{n,W}
=
k_{p,N}\epsilon_{n,W,N}
=\text{常数},
}
\]

\[
\boxed{
\widehat\epsilon_{n,D}
=
k_{p,N}\epsilon_{n,D,N}
=a\widehat\epsilon_{n,W}.
}
\]

### 归一化尾场

\[
\boxed{
\frac{eE_{z,N}}
{m_ec^2k_{p,N}}
=\text{常数}.
}
\]

## 不能同时严格成立

\[
\boxed{
k_{p,N}\sigma_{r,W,N}
=\text{常数}
}
\]

和

\[
\boxed{
k_{p,N}\sigma_{r,D,N}
=\text{常数}
}
\]

不能在固定 witness 注入能量、能量逐级增长以及无发射度变化的 handoff 下同时成立。

witness 的无量纲束斑可以保持不变；driver 的匹配无量纲束斑必须按

\[
\boxed{
k_{p,N}\sigma_{r,D,N}
=
\sqrt a\,
k_{p,N}\sigma_{r,W,N}
\left(
\frac{\gamma_{i,W}}{\gamma_{D,N}}
\right)^{1/4}
}
\]

逐级变化。

---

# 10. driver 与 witness 的完整固定关系

同一级 \(N\) 中，参数不能任意设置，而应满足：

\[
\boxed{
\frac{Q_{W,N}}{Q_{D,N}}
=
\frac1a
=
\frac{\eta}{R}
}
\]

以及

\[
\boxed{
\frac{
\nu_WS_{r,W}^2S_{z,W}
}{
\nu_DS_{r,D,N}^2S_{z,D}
}
=
\frac1a.
}
\]

Handoff 满足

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

\[
\boxed{
\widehat\epsilon_{n,D}
=
a\widehat\epsilon_{n,W},
}
\]

\[
\boxed{
\gamma_{D,N+1}
=
\gamma_{i,W}
+
R^N\Delta\gamma_{W,0}.
}
\]

纵向 handoff 所需压缩因子为

\[
\boxed{
C_{z,N}
=
\frac{\sigma_{z,D,N+1}}
{\sigma_{z,W,N}}
=
\frac{S_{z,D}}{aS_{z,W}},
}
\]

它与级数无关。

横向 handoff 的目标则随能量变化，因为

\[
\boxed{
S_{r,D,N+1}
=
\sqrt a\,S_{r,W}
\left(
\frac{\gamma_{i,W}}
{\gamma_{D,N+1}}
\right)^{1/4}.
}
\]

---

# 11. 最准确的物理结论

这个级联可以保持的是“部分自相似”：

\[
\boxed{
\text{电荷—纵向分布—密度—尾场—无量纲发射度自相似}.
}
\]

不能保持的是：

\[
\boxed{
\text{driver 和固定能量注入 witness 的匹配横向实空间同时严格自相似}.
}
\]

原因不是发射度归一化错误，而是同一个 \(W_N\) 成为 \(D_{N+1}\) 后：

\[
\epsilon_n\ \text{近似不变},
\]

但其能量从固定的

\[
\gamma_{i,W}
\]

变成逐级增长的

\[
\gamma_{D,N+1}
=
\gamma_{i,W}+R^N\Delta\gamma_{W,0}.
\]

匹配束斑又满足

\[
k_p\sigma_r
\propto
\sqrt{k_p\epsilon_n}\,\gamma^{-1/4},
\]

所以 driver 的归一化匹配束斑必然随能量减小。

因此推荐把模型写成：

\[
\boxed{
\begin{aligned}
&\text{driver、witness 的纵向模板分别固定；}\\
&\text{witness 注入横向模板固定；}\\
&\text{driver 横向匹配尺寸由真实 }\gamma_{D,N}\text{ 逐级计算。}
\end{aligned}
}
\]

这套关系与固定 witness 注入能量、逐级能量增长以及 \(W_N\rightarrow D_{N+1}\) 三个条件完全一致。
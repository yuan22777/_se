# 讀懂 lean-minilib：Lean 到底證明了什麼？為什麼這樣就算「證明完畢」？

> 這份文件談的是「證明觀」，不是 API 手冊。專案的模組清單與使用方式見 [`README.md`](README.md)。
> 使用opencode

---

## 0. 一句話版本

`lean-minilib` 把數學命題寫成 **Lean 的型別**，把證明寫成 **佔據該型別的項（term）**。
當 `lake build` 通過、且公理稽核顯示沒有 `sorry`、也沒有白名單以外的公理時，
這些定理就**相對於本庫明列的公理**全部成立——這就是本專案所謂的「證明完畢」。

它不是「跑了很多測試看起來沒錯」，也不是「Lean 這個 AI 說它對」；
它是「一個小到可以人工審視的 kernel，機械地檢查了一條條形式推導」。

---

## 1. 這個資料夾在證明什麼？

`Minilib/` 是一個不依賴 Mathlib、只用 Lean 4 core 的「小型 mathlib」：

- 201 個模組檔、約 28,000 行、2,276 條 `theorem`／`lemma`（以 `lakefile.toml` 的 v1.165.0 為準）。
- 涵蓋邏輯、集合、數論、群環域、線性代數、多項式、實分析、測度論、機率、
  泛函分析、拓撲、微分幾何、複變函數等。
- 每個模組檔頭都列出「本層新增了哪些公理」，彙整在 [`doc/axioms.md`](doc/axioms.md)。

它證明的不是單一一句話，而是**一整批有明確陳述的全稱命題**，例如：

| 類型 | 實際證明的命題（節錄） |
|---|---|
| 數論 | 算術基本定理、Bézout 恆等式、中國剩餘定理、Wilson 定理、Fermat 二平方和、質數無限多 |
| 線性代數 | 對任意 `n` 與任意交換環，`det(AB) = det A · det B`、Cayley–Hamilton、`det Aᵀ = det A` |
| 分析 | 微積分基本定理、均值定理、Taylor 定理、Riemann 積分、Fubini、Green 定理 |
| 機率 | 弱／強大數法則、中央極限定理（de Moivre–Laplace） |
| 複變 | Cauchy 積分公式、Liouville 定理、代數基本定理、最大模原理 |
| 泛函分析 | Banach 壓縮映射、Baire 範疇定理、一致有界原理、開映射定理、Riesz 表示定理 |

重點是：這些命題多半是**全稱量化**的，不是抽樣驗證。
例如「對所有 `n`、所有交換環」都成立，而不是「`n = 1, 2, 3` 時測過」。

---

## 2. Lean 的證明觀：命題即型別，證明即項

Lean 基於 **Curry–Howard 對應**：

- 一個命題 `p : Prop` 就是一個**型別**。
- 「`p` 為真」等價於「型別 `p` 有一個元素」。
- 一個證明 `h : p` 就是型別 `p` 的一個**項**。
- 推導規則就是型別的建構與消去：
  - `fun hp => ...` 是「蘊含引入」（→ 的 introduction）。
  - `h hp` 是「蘊含消去」（modus ponens）。
  - `And.intro`／`h.left`／`h.right` 對應 `∧` 的引進與消去。
  - `Or.inl`／`Or.inr`／`cases` 對應 `∨`。
  - `Exists.intro`／`Exists.elim` 對應 `∃`。
  - `False.elim` 是爆炸原理：從 `False` 可以生出任何型別的元素。

因此「寫證明」其實是「寫一個型別正確的程式」。看一個最單純的例子：

```lean
-- Minilib/Logic.lean
theorem and_comm {p q : Prop} : p ∧ q ↔ q ∧ p :=
  ⟨fun h => ⟨h.right, h.left⟩, fun h => ⟨h.right, h.left⟩⟩
```

這個定理的型別是 `p ∧ q ↔ q ∧ p`。右邊不是一段文字論證，而是一個**函數對**：
第一個函數吃 `p ∧ q` 的證明、吐出 `q ∧ p` 的證明；第二個函數反過來。
Lean 的 kernel 會檢查這兩個函數的型別是否真的符合宣稱。

再看一個需要「假設然後製造矛盾」的例子：

```lean
-- Minilib/Logic.lean:175
theorem russell {α : Type} (r : α → α → Prop) :
    ¬ ∃ s, ∀ x, r x s ↔ ¬ r x x := by
  intro ⟨s, hs⟩
  have h := hs s
  have hn : ¬ r s s := fun hr => h.mp hr hr
  exact hn (h.mpr hn)
```

逐步的型別意義是：

1. `intro ⟨s, hs⟩`：假設存在這樣的 `s`，並把假設拆成 `s` 與 `hs : ∀ x, r x s ↔ ¬ r x x`。
2. `have h := hs s`：特例化到 `x = s`，得到 `r s s ↔ ¬ r s s`。
3. `have hn : ¬ r s s`：若 `r s s` 成立，則由 `h.mp` 得到 `¬ r s s`，矛盾。
4. `exact hn (h.mpr hn)`：但 `h.mpr hn` 又給出 `r s s`，與 `hn` 矛盾。

每一步都只是把已知型別的項組合起來。kernel 不需要「理解理髮師悖論」，
它只需要確認這些項的型別能接得起來。這就是形式證明的機械性。

---

## 3. 「證明完畢」的判定機制

一份形式證明要被接受，必須同時滿足三件事。

### 3.1 kernel 型別檢查通過

Lean 的 **trusted kernel** 會逐項檢查：這個項真的屬於它宣稱的型別嗎？
只要有一個地方接錯，編譯就失敗。`by ...` 後面的 tactic 只是「產生項的程式」；
tactic 可以很花俏，但最後產物仍然要過 kernel。這是不可繞過的關卡。

### 3.2 沒有 `sorry`

`sorry` 會偷偷引入 `sorryAx`，讓任何命題都「看起來」被證了。
本專案的 [`scripts/AxiomAudit.lean`](scripts/AxiomAudit.lean) 會對
`Minilib` 命名空間下**每一個**常數（定理、定義、實例、結構）計算公理依賴：

```lean
-- scripts/AxiomAudit.lean:14
def allowedAxioms : List Name :=
  [``propext, ``Quot.sound, ``Classical.choice,
   `Minilib.em, `Minilib.Real, `Minilib.instLinearOrderedFieldReal, `Minilib.completeness]
```

一旦某個常數依賴清單外的公理（包含 `sorryAx`），稽核就報錯、CI 失敗：

```lean
-- scripts/AxiomAudit.lean:31
unless allowedAxioms.contains a do bad := bad.push (name, a)
```

所以「證明完畢」不是靠作者口頭保證，而是靠一支會讓 CI 變紅的程式自動檢查。

### 3.3 依賴的公理在可接受清單內

本庫刻意把公理壓到很少。邏輯層只有一條：

```lean
-- Minilib/Logic.lean:21
axiom em (p : Prop) : p ∨ ¬ p
```

實數層只有三條：

```lean
-- Minilib/Real.lean:22, 25, 41
axiom Real : Type
axiom instLinearOrderedFieldReal : LinearOrderedField Real
axiom completeness (s : Set Real) :
    (∃ x, x ∈ s) → (∃ b, ∀ x ∈ s, x ≤ b) →
    ∃ L, (∀ x ∈ s, x ≤ L) ∧ (∀ b, (∀ x ∈ s, x ≤ b) → L ≤ b)
```

其餘的代數結構（群、環、域）與機率空間，公理就是 class 的欄位——
「什麼叫群」的定義本身。再加上 Lean 標準的三條
（`propext`、`Quot.sound`、`Classical.choice`），就是整個函式庫的信任邊界。

任何時候都可以自己查：

```lean
#print axioms Minilib.ProbSpace.p_compl
```

---

## 4. 為什麼這樣「就算」證明完畢？

### 4.1 形式證明的定義

在數理邏輯裡，形式證明是：**從公理出發，依推理規則，一步一步得到的有限符號序列**。
Lean 的 kernel 就是這個「推理規則」的機械檢查器。只要：

1. 命題被正確地形式化成 Lean 的型別；
2. 提供了一個項，通過 kernel 的型別檢查；
3. 該項只依賴可接受的公理；

那麼在形式證明的意義上，它就是完畢的。這不是「還缺一步」，而是定義上已經完成。

### 4.2 它是「相對於公理」的定理

嚴謹地說，本庫證明的是：

> 若 `em`、`Real` 的三條公理、各 class 的欄位，以及 Lean 標準三公理成立，
> 則 `Minilib` 裡的每一條定理成立。

這是**條件式真理**，不是無條件真理。我們沒有、也不可能在系統內證明這些公理本身一致
（Gödel 的結果擋住了這件事）。但我們可以把信任集中到少數、標準、可人工審視的公理上。
這正是本專案的第一原則：**公理透明**。

### 4.3 它沒有「偷偷假設結論」

這是初學者最常懷疑的地方。以下是幾個常見誤解與澄清：

- **「`grind` 是不是魔術？」** `grind` 只是 core 提供的 tactic，最後仍產生一個要被 kernel 檢查的項；
  它也可能用到 `Classical.choice` 等標準公理，這些都在白名單內，並且會被稽核記錄。
- **「`Classical.choice` 算不算作弊？」** 它是 Lean 標準的選擇公理，屬於一般數學慣例；
  本庫把它明確列在白名單，而不是藏起來。
- **「`Real` 用公理定義，是不是沒證明實數存在？」** 是的，本庫**直接公理化實數**，
  不從有理數构造。因此所有實數定理都是「相對於實數公理」成立。這是刻意的取捨
  （見 [`doc/dev-guide.md`](doc/dev-guide.md) §1.4）。
- **「`sorry` 呢？」** CI 的公理稽核會讓它現形，無法混進最終成果。

### 4.4 build 成功就是全庫驗收

`lake build` 會編譯所有模組與 `Examples/`。`Examples` 同時是迴歸測試：
只要編譯通過，所有範例也都成立。再加上 `AxiomAudit` 與
`scripts/budget.sh`（可讀性規則）、`scripts/gen_theorems.py --check`（文件同步），
就構成完整的驗收鏈。

---

## 5. 這個專案的設計，如何讓「證明完畢」更可被信任？

1. **不依賴 Mathlib**：信任面只有 Lean kernel、core 與本庫少數公理。
2. **公理集中且可見**：每層檔頭列公理，`doc/axioms.md` 彙整；
   很多層（`Set`、`Geometry`、`Polynomial`、`Complex`…）是**零新增公理**。
3. **分層依賴**：上層只依賴下層，依賴圖可追。
4. **自動稽核**：`AxiomAudit` 對每個常數做 `collectAxioms`，白名單外即失敗。
5. **可重現**：`lean-toolchain` 固定 Lean 版本（`leanprover/lean4:v4.36.0`）。

這些設計回答的不是「數學對不對」，而是「**我們憑什麼相信這份形式證明**」：
因為信任邊界小、寫得出來，而且檢查是自動的。

---

## 6. 誠實的邊界：它不是什麼

形式證明很強，但它保證的範圍必須說清楚：

- **不保證形式化忠實。** 如果定理的 statement 寫錯（例如漏了一個假設），
  證明再完美也只是證了別的東西。Statement 與課本定義是否一致，仍需人審。
- **不保證公理一致。** 我們只能說「若公理一致，則定理一致」。
- **不保證 kernel 無 bug。** 但 kernel 很小、可審視，這是實務上可接受的信任基礎。
- **不是自動發現數學。** 定理與證明都是人寫的；Lean 負責檢查，不負責靈感。
- **有建模取捨。** 例如測度取實數值、有限測度；距離用「距離平方」避免開方；
  這些是為了控制規模的選擇，已在文件中標明。

換句話說：「證明完畢」的意思是**形式義務已履行**，不是「宇宙真理已被窮盡」。

---

## 7. 自己動手驗證

```bash
lake build
lake env lean scripts/AxiomAudit.lean
./scripts/budget.sh
```

或針對單一定理查公理依賴：

```lean
import Minilib

#print axioms Minilib.and_comm
#print axioms Minilib.russell
#print axioms Minilib.ProbSpace.p_compl
```

閱讀原始碼時，建議用 VS Code 的 Lean 4 擴充套件打開 `Minilib/*.lean`，
把游標停在證明中的任一位置，Infoview 會顯示當下的目標與可用假設——
你會看到每個 tactic 如何一步步把目標型別填滿。

---

## 8. 結論

`lean-minilib` 證明的，是一大批**明確陳述的數學命題**；
它之所以「算證明完畢」，是因為：

> 每個命題都被寫成型別，每個證明都是通過 kernel 型別檢查的項，
> 而且整個函式庫只依賴一份簡短、公開、可稽核的公理清單——沒有 `sorry`。
>
> 於是「若這些公理成立，則這些定理成立」這句話，已經被機械地、可重現地確認。

這就是形式證明的契約：把「為什麼可信」從個人的權威，轉移到可檢查的推導與可審視的公理上。

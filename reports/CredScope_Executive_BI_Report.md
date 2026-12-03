# CredScope — Executive Credit Risk & Loan Portfolio Intelligence Report

> **Synthetic Data Disclosure:** All borrower profiles, applications, disbursements, repayment histories, delinquency buckets, defaults, and recoveries reported herein are **100% synthetically generated and simulated** for banking analytics demonstration purposes.  
> **Portfolio Valuation Cutoff (`AS_OF_DATE`):** `2025-12-31` | **Origination Horizon:** `2024-01-01` to `2025-06-30` (18 monthly vintages) | **Repayment Ledger:** 24 calendar months (`2024-01` to `2025-12`)

---

## Executive Portfolio Snapshot

Across **15,000 loan applications** from **10,000 unique synthetic borrowers**, CredScope approved **10,580 applications** (**70.53%** approval rate) and funded **10,000 loans** (**94.52%** pull-through) representing **$238,577,700** in gross principal disbursements.

| Metric | Audited Value (As of 2025-12-31) | Canonical Definition Basis |
| :--- | ---: | :--- |
| **Total Loan Disbursement** | `$238,577,700.00` | Sum of original principal across 10,000 disbursed loans |
| **Outstanding Principal (Open Book)** | `$142,079,343.37` | Gross contractual unpaid principal across 9,176 open loans (pre-write-off) |
| **Total Repayments Collected** | `$121,909,806.79` | `$96.50M` principal + `$25.07M` interest + `$339.5K` late fees |
| **Collection Efficiency** | `90.22%` | Cohort-matched regular collections (`$105.35M`) / scheduled due (`$116.77M`) |
| **On-Time / Overdue Installment Rate** | `75.66%` / `11.88%` | Share of scheduled installments due `<= 2025-12-31` |
| **Default Rate (Loan Count / Disbursed)** | `12.63%` / `12.42%` | `1,263` loans at `>= 90 DPD` (Basel III / IFRS 9 Stage 3) |
| **PAR 30 / PAR 60 / PAR 90** | `19.08%` / `14.82%` / `12.48%` | `$27.11M` / `$21.06M` / `$17.73M` open principal at risk |
| **Post-Default Recovery Rate** | `30.65%` | `$7.84M` collections agency recoveries / `$25.57M` EAD |
| **Weighted Average Interest Rate (WAIR)** | `12.63%` | Exposure-weighted contractual APR (simple avg: `12.70%`) |

---

## 14 Key Analytical Findings & Strategic Recommendations

### Finding 1 — Sharp Nonlinear Credit Risk Cliff Below Bureau Score 660
- **Observed Trend:** Loan default incidence and Portfolio at Risk escalate slowly between Super-Prime and Prime borrowers, then spike sharply once credit scores drop into Near-Prime (`580–659`) and Subprime (`<580`).
- **Supporting Figures:** Default rates climb from **3.37%** (`780+`) and **3.87%** (`740–779`) to **7.35%** (`700–739`) and **8.79%** (`660–699`), before jumping to **21.29%** (`620–659`), **24.53%** (`580–619`), **38.68%** (`550–579`), and **40.17%** (`<550`). Aggregate tier default rates are **3.65%** (Super-Prime), **8.13%** (Prime), **22.43%** (Near-Prime), and **39.11%** (Subprime — **10.7×** Super-Prime), with Subprime PAR 30 reaching **57.67%** across `$4.57M` open principal.
- **Relevant SQL Query:** `Q19` (*Default Rate & PAR 30/60/90 Across Credit Tiers and 50-Point Score Bands*) & `Q37` in [`sql/05_analytical_queries.sql`](../sql/05_analytical_queries.sql).
- **Financial Interpretation:** The 660 bureau score boundary marks a structural regime change in repayment resilience rather than a smooth linear slope; credit loss density concentrates heavily in the bottom 34% of originated loan volume (`3,395` Near-Prime + Subprime loans).
- **Business Implications:** Applying uniform underwriting documentation and ticket caps across the `580–659` Near-Prime tier exposes the balance sheet to disproportionately high Stage 3 migration.
- **Recommended Action:** Introduce tiered underwriting gates at score `660` and `620`—requiring verified bank cash-flow statements, tighter maximum loan sizes, and mandatory Auto-Debit ACH enrollment for applicants below `660`.
- **Suggested Monitoring KPI:** Monthly originated volume share and 6-month cumulative default rate segmented at `<580`, `580–619`, `620–659`, and `660+`.

---

### Finding 2 — Risk-Based APR Pricing Does Not Scale Proportionally with Subprime & Near-Prime Loss Step-Ups
- **Observed Trend:** While contract APR rises monotonically from Super-Prime down to Subprime, incremental pricing spreads widen much more slowly than incremental realized default rates.
- **Supporting Figures:** Stepping from **Super-Prime** (`10.15%` avg APR, `3.65%` default) to **Prime** (`11.99%` APR, `8.13%` default) adds **+1.84 pp** APR against **+4.48 pp** default. Moving from **Prime** to **Near-Prime** (`14.96%` APR, `22.43%` default) adds only **+2.97 pp** APR against a **+14.30 pp** surge in defaults. Moving from **Near-Prime** to **Subprime** (`18.08%` APR, `39.11%` default) adds **+3.12 pp** APR while default climbs another **+16.68 pp** (PAR 90 reaches **37.36%**).
- **Relevant SQL Query:** `Q37` (*Risk-Based Pricing Effectiveness — APR Spread vs. Realized Default Step-Up*).
- **Financial Interpretation:** Risk-based interest spreads appear under-calibrated relative to observed default and unrecovered loss severity in the Near-Prime and Subprime tiers, compressing risk-adjusted margin.
- **Business Implications:** Expanding Subprime/Near-Prime volume under current pricing grids risks adverse unit economics; raising APRs aggressively alone can also trigger adverse selection, so underwriting cutoffs and collateral/size limits must complement pricing adjustments.
- **Recommended Action:** Re-calibrate risk-based pricing grids alongside maximum exposure caps and shorter permitted tenures for Near-Prime and Subprime tiers, and evaluate credit-limit reductions rather than rate hikes alone for borderline applicants.
- **Suggested Monitoring KPI:** Risk-Adjusted Net Yield Spread (`Realized Interest & Fee Yield − Annualized Net Loss Rate`) by Credit Tier and Internal Risk Grade.

---

### Finding 3 — SMB Working Capital Drives Top Disbursed Volume Yet Ranks Last in Risk-Adjusted Yield
- **Observed Trend:** `SMB Working Capital` exhibits extreme asymmetry between capital deployment share and credit performance, generating the highest originated volume while suffering the worst delinquency and weakest realized net spread.
- **Supporting Figures:** Across just **1,229 loans** (12.3% of count, average ticket **`$45,133`**), `SMB Working Capital` accounts for **`$55.47M`** disbursed (**23.25%** of total capital, #1) and **`$29.87M`** open principal (**21.02%**, #2). However, it records the highest default rate (**19.20%**), highest PAR 30 (**31.76%**), highest PAR 90 (**21.59%**), lowest collection efficiency (**85.63%**), and **`$6.45M`** in net unrecovered EAD against **`$6.49M`** in collected interest — yielding a realized net spread on disbursed capital of just **+0.08%** (Rank #6 of 6 products).
- **Relevant SQL Query:** `Q07` (*Portfolio Exposure Concentration*), `Q18` (*PAR 30/60/90 by Product*), `Q13` (*Collection Efficiency by Product*), and `Q36` (*Risk-Adjusted Yield Proxy*).
- **Financial Interpretation:** Unsecured large-ticket SMB credit combines high single-loan dollar severity with elevated operating volatility; contractual WAIR of **15.62%** barely covers realized unrecovered default exposure.
- **Business Implications:** Without enhanced business cash-flow underwriting or partial collateral/UCC lien structures, SMB Working Capital represents the portfolio's single largest threat to capital adequacy.
- **Recommended Action:** Cap unsecured SMB Working Capital exposure per borrower, require minimum 12-month verified business bank cash-flow coverage ratios, and segregate SMB collections into a specialized commercial workout team.
- **Suggested Monitoring KPI:** SMB Working Capital PAR 30, PAR 90, Single-Borrower Exposure Concentration, and Cohort Net Spread on Disbursed Principal.

---

### Finding 4 — Collateralized Products Deliver Superior Resilience and Over 2× Higher Post-Default Recoveries
- **Observed Trend:** Secured / property-linked facilities (`Auto Finance` and `Home Improvement`) outperform unsecured consumer and business products across both default avoidance and post-default loss recovery.
- **Supporting Figures:** `Auto Finance` holds the #1 share of open principal (**`$31.41M`**, 22.11%) with the lowest default rate (**8.63%**), lowest PAR 90 (**5.98%**), highest collection efficiency (**93.88%**), and **47.97%** post-default recovery (`$1.73M` recovered on `$3.61M` EAD). `Home Improvement` ranks #1 in risk-adjusted realized net spread (**+6.02%**), posting **9.54%** default, **6.22%** PAR 90, **93.62%** collection efficiency, and **48.77%** recovery (`$1.53M` on `$3.14M` EAD). By contrast, unsecured recovery rates drop to **19.14%** (`Personal Unsecured`), **22.97%** (`Debt Consolidation`), **26.26%** (`SMB Working Capital`), and **27.46%** (`Education Loan`).
- **Relevant SQL Query:** `Q22` (*Post-Default Recovery Rate & Net Exposure at Risk*) & `Q36` (*Risk-Adjusted Yield Proxy*).
- **Financial Interpretation:** Lower contractual WAIR on Auto (`9.30%`) and Home Improvement (`10.98%`) is more than offset by dramatically lower loss incidence and ~20–29 percentage points higher recovery severity protection.
- **Business Implications:** Rebalancing portfolio growth allocation toward secured Auto Finance and Home Improvement stabilizes earnings volatility and lowers regulatory capital consumption per dollar lent.
- **Recommended Action:** Prioritize marketing and partner-channel origination capacity for Auto Finance and Home Improvement while reviewing recovery agency SLA benchmarks and settlement workflows on unsecured charge-off pipelines.
- **Suggested Monitoring KPI:** Collateralized Portfolio Share (%), Loss Given Default proxy (`1 − Recovery Rate`), and Product Risk-Adjusted Return Rank.

---

### Finding 5 — High Debt-to-Income (`45%+`) Compounds Default Risk Even Within Prime and Super-Prime Tiers
- **Observed Trend:** High post-loan Debt-to-Income (`DTI >= 45%`) severely erodes repayment performance across *every* credit tier, turning ostensibly safe Prime and Super-Prime borrowers into elevated-risk accounts.
- **Supporting Figures:** Within **Super-Prime (`740+`)**, default rises **5.6×** from **1.67%** (`25–34.9% DTI`, PAR 30 = `2.15%`) to **9.33%** (`45%+ DTI`, PAR 30 = `18.26%`, `$7.78M` open principal). Within **Prime (`660–739`)**, default nearly triples from **4.52%** (`<25% DTI`) to **13.00%** (`45%+ DTI`, PAR 30 = `23.36%`, **`$20.18M`** open principal). In **Near-Prime** and **Subprime**, `45%+ DTI` drives PAR 30 to **45.43%** and **66.27%**, respectively.
- **Relevant SQL Query:** `Q23` (*Debt-to-Income Stress Matrix Stratified by Credit Tier*) & `Q03` (*Primary Rejection Drivers*).
- **Financial Interpretation:** Bureau credit scores reflect historical willingness/ability to pay prior debts, whereas post-loan DTI measures forward cash-flow capacity after layering on the new installment. High scores do not insulate over-leveraged households from payment shock.
- **Business Implications:** Approving `$27.96M` in open Prime/Super-Prime exposure above 45% DTI created an avoidable "silent risk" pocket masked by strong headline average bureau scores.
- **Recommended Action:** Enforce hard DTI ceilings by credit tier (e.g., `<= 42%` for Prime/Super-Prime, `<= 38%` for Near-Prime, `<= 35%` for Subprime) and deploy automated counter-offers that reduce approved principal when requested amounts breach DTI thresholds.
- **Suggested Monitoring KPI:** Funded Volume Share with Post-Loan DTI `>= 45%` and PAR 30 Stratified by Credit Tier × DTI Band.

---

### Finding 6 — Loan Tenure Correlates Positively with Delinquency (Plus Simpson's Paradox & Survivorship Compression at 12 Months)
- **Observed Trend:** Portfolio-wide `30+ DPD` loan incidence rises monotonically with contractual loan tenure, while within-product default rates rise consistently from shorter to longer tenures—despite two classic portfolio confounding effects on 12-month loans: product-mix confounding (Simpson's Paradox) and payoff survivorship compression on open-balance PAR 30.
- **Supporting Figures:** Share of funded loans at `30+ DPD` climbs strictly from **14.92%** (12m) $\rightarrow$ **15.58%** (24m) $\rightarrow$ **17.46%** (36m) $\rightarrow$ **20.71%** (48m) $\rightarrow$ **20.79%** (60m). Aggregate default moves from **12.34%** (12m) down to **10.56%** (24m), then climbs steadily to **11.93%** (36m), **13.81%** (48m), and **14.76%** (60m). Controlling for product mix (`Q20`) resolves this Simpson's Paradox: 12-month tenures exist exclusively in higher-risk `Personal Unsecured` and `SMB Working Capital`, and within individual products, default climbs sharply with tenure (e.g., `Debt Consolidation`: **12.15%** at 24m $\rightarrow$ **18.27%** at 60m; `Auto Finance`: **6.32%** at 24m $\rightarrow$ **11.54%** at 60m). Note also that open-balance PAR 30 on 12m loans sits at **47.07%** because **56.35%** of 12m loans have already matured and paid off, shrinking the performing open-principal denominator.
- **Relevant SQL Query:** `Q20` (*Loan Tenure vs. Delinquency & Default Rate — Portfolio & Product-Controlled*).
- **Financial Interpretation:** Longer tenures amortize principal slower (keeping balance at risk elevated longer) and may correlate with payment-constrained borrowers stretching installments to reduce monthly cash outflow.
- **Business Implications:** Aggregate tenure reporting without product stratification can mislead risk committees into under-estimating 48- and 60-month tail exposure.
- **Recommended Action:** Restrict 48- and 60-month tenures on unsecured products (`Debt Consolidation`, `Personal Unsecured`, `Education Loan`) to Prime/Super-Prime borrowers with DTI `< 40%`.
- **Suggested Monitoring KPI:** Product-Controlled PAR 30 and Cumulative Default Rate for `48m` and `60m` Terms.

---

### Finding 7 — H2 2024 Origination Vintages Experienced Sharp Credit Deterioration Confirmed at Equal Seasoning
- **Observed Trend:** Equal-seasoning vintage analysis isolates a pronounced deterioration in credit performance for H2 2024 (`2024-Q3` and `2024-Q4`) cohorts relative to both H1 2024 baselines and tightened H1 2025 originations.
- **Supporting Figures:** At standardized **MOB 6** (removing right-censoring bias), cumulative 90+ DPD default more than doubled from **2.94%** in **H1 2024** to **6.57%** in **H2 2024** (`3,806` loans, `$91.09M` disbursed), before receding to **3.71%** in **H1 2025**. Concurrently, Early Payment Defaults (first missed installment in MOB 1–3) jumped from **2.15%** (`2024-Q1`) and **1.87%** (`2024-Q2`) to **4.43%** (`2024-Q3`) and **5.17%** (`2024-Q4`). Revenue-to-net-unrecovered-EAD coverage dropped from **2.43×** (`2024-Q1`) and **2.24×** (`2024-Q2`) down to **1.15×** (`2024-Q3`) and **1.19×** (`2024-Q4`).
- **Relevant SQL Query:** `Q24` (*Monthly Origination Vintage Matrix*), `Q25` (*Underwriting Regime Comparison*), `Q21` (*Early Payment Default*), and `Q29` (*Origination Quarter Net Economics*).
- **Financial Interpretation:** Looser underwriting intake during the H2 2024 expansion (monthly approval rates rose to **71.0%–73.4%** in Jul–Oct 2024 alongside lower average credit scores of `687.5`) materially degraded cohort quality and cut revenue loss-coverage ratios nearly in half.
- **Business Implications:** Headline portfolio default metrics lag underwriting shifts by 6–9 months; without MOB-standardized vintage triggers, growth campaigns can lock in large low-quality vintages before aggregate NPL ratios alert management.
- **Recommended Action:** Institute automated monthly vintage guardrails tied to **MOB 3 EPD** and **MOB 6 Cumulative 30+ / 90+ DPD**, automatically pausing expansion overrides if a cohort breaches baseline tolerance by `> 150 bps`.
- **Suggested Monitoring KPI:** MOB 3 First-Payment/Early-Payment Default Rate (%) and MOB 6 Standardized Vintage Default Curve.

---

### Finding 8 — 83.5% of All Defaults Initiate Within the First 9 Months on Book
- **Observed Trend:** Empirical time-to-default hazard analysis demonstrates that default onset is heavily front-loaded across the first three quarters of a loan's lifecycle.
- **Supporting Figures:** Among all **1,263 defaulted loans**, **25.57%** (`323` loans) missed their first unpaid installment in **MOB 1–3** (Early Payment Default), **55.66%** (`703` loans) initiated distress by **MOB 6**, and **83.53%** (`1,055` loans) initiated distress by **MOB 9** (`86.14%` by MOB 10). Peak single-month onset occurs at **MOB 3** (`145` defaults, 11.48%) and **MOB 4** (`135` defaults, 10.69%).
- **Relevant SQL Query:** `Q27` (*Time-to-Default Hazard Curve*) & `Q26` (*Loan Ageing Analysis*).
- **Financial Interpretation:** Loans that successfully clear their first 9–10 scheduled installments exhibit dramatically lower marginal default hazard thereafter as amortization builds borrower equity and payment habit stabilizes.
- **Business Implications:** Uniform collections and customer-engagement effort across all loan ages wastes resources on seasoned performing loans while under-investing during the highest-hazard MOB 1–9 onboarding window.
- **Recommended Action:** Deploy a structured "First 9-Month Onboarding & Early-Warning Program" featuring pre-due SMS/app reminders, ACH auto-pay incentives at origination, and rapid 5-day grace-period outreach on first missed installments.
- **Suggested Monitoring KPI:** First-Payment Default (FPD) Rate, MOB 1–9 Cure Rate (`1–29 DPD` returning to `Current`), and Roll Rate from `1–29` to `30–59 DPD`.

---

### Finding 9 — Unstable Employment Segments Show Up to 5.9× Higher Default Incidence
- **Observed Trend:** Borrower employment stability strongly stratifies credit performance, with transitional and gig-economy workers experiencing severe delinquency relative to salaried public and corporate employees.
- **Supporting Figures:** Default rates span **7.14%** (`Salaried - Public Sector`, PAR 30 = `11.39%`) and **9.40%** (`Salaried - Corporate`, PAR 30 = `13.53%`, `$66.90M` open principal) up to **13.99%** (`Small Business Owner`, PAR 30 = `24.32%`), **17.36%** (`Self-Employed`, PAR 30 = `27.25%`), **28.15%** (`Gig / Contract`, PAR 30 = `37.85%`, `$9.68M` open principal), and **42.11%** (`Unemployed / Transitional`, PAR 30 = `75.57%`).
- **Relevant SQL Query:** `Q30` (*Borrower Risk Segmentation by Employment Category*) & `Q31` (*High-Risk Micro-Segments*).
- **Financial Interpretation:** Income volatility directly governs installment-to-installment cash-flow continuity; salaried payroll stability provides a durable repayment buffer even across modest income levels.
- **Business Implications:** Cross-segment hotspots (`Q31`) show 8 micro-segments exceeding **1.9×–4.2×** the portfolio average default rate—led by `Subprime × Small Business Owner` (**52.78%**, `4.18×`), `Subprime × Gig / Contract` (**49.56%**, `3.92×`), `Near-Prime × Unemployed / Transitional` (**39.58%**, `3.13×`), and `Near-Prime × Gig / Contract` (**31.78%**, `2.52×`, `$5.17M` open principal across 450 loans).
- **Recommended Action:** Require verified 6-month average deposit stability for `Gig / Contract` and `Self-Employed` applicants, tighten policy exceptions for `Unemployed / Transitional` applicants, and flag the 8 hotspot micro-segments (`Q31`) for enhanced monthly risk committee review.
- **Suggested Monitoring KPI:** Default Rate & PAR 30 by Employment Category and Active Exposure in Top-8 Risk Hotspot Segments (`$`).

---

### Finding 10 — Pre-Default `60–89 DPD` Pipeline Concentrates `$3.33M` Across 212 Loans, Led by High-Ticket SMB Facilities
- **Observed Trend:** Immediately behind the `$17.73M` non-performing book sits an active delinquency pipeline of `$15.33M` across `1–29 DPD` (`$5.95M`), `30–59 DPD` (`$6.05M`), and `60–89 DPD` (`$3.33M`), with the top 25 accounts in `60–89 DPD` alone accounting for over a quarter of imminent Stage 3 migration dollars.
- **Supporting Figures:** Across all **212 active loans** in `60–89 DPD` (`$3,330,208` open principal), the **top 25 highest-exposure accounts** (`Q38`) represent **`$883,800`** (**26.5%** of the entire 60–89 DPD dollar pool!). Notably, **8 of the top 10** accounts are `SMB Working Capital` loans, and the #1 watchlist facility (`LN-006191`, `$72,447` at `84 DPD`) belongs to a Prime-score (`735`) borrower with **57.85% DTI**.
- **Relevant SQL Query:** `Q17` (*Portfolio Delinquency Bucket Distribution*) & `Q38` (*Collections Intervention Watchlist — Top 25 Pre-Default Loans*).
- **Financial Interpretation:** Because exposure distribution is heavily skewed by SMB ticket sizes, rescuing even a small subset of top-exposure `60–89 DPD` accounts through structured modification or cure plans protects a disproportionate share of open capital from 90+ DPD transition.
- **Business Implications:** FIFO or unweighted collections queues under-prioritize high-dollar accounts sitting days away from Stage 3 default.
- **Recommended Action:** Implement balance-weighted collections prioritization routing all `60–89 DPD` accounts with `outstanding_principal >= $25,000` to senior restructuring specialists with pre-approved temporary payment-plan authority.
- **Suggested Monitoring KPI:** `60–89 DPD` to `90+ DPD` Monthly Roll Rate (Dollar-Weighted %) and Cure Rate on Top-25 Watchlist Accounts.

---

### Finding 11 — Internal Underwriting Scorecard Rank-Orders Risk Well, Yet Realized Defaults Exceed Point-in-Time Predicted PD
- **Observed Trend:** CredScope's internal underwriting grades (`A` through `F`) separate realized default monotonically, confirming strong discriminatory power, while realized cumulative default rates sit systematically above initial `underwriting_pd` estimates.
- **Supporting Figures:** Realized default scales monotonically across Grade **A** (`3.73%`, 3,886 loans), Grade **B** (`7.42%`, 2,008 loans), Grade **C** (`14.56%`, 1,649 loans), Grade **D** (`21.95%`), Grade **E** (`31.02%`), and Grade **F** (`38.28%`). However, average `underwriting_pd` on Grade A (`1.11%`), Grade B (`3.84%`), and Grade C (`7.70%`) under-predicts multi-year cumulative defaults observed over the 6–24 month observation window.
- **Relevant SQL Query:** `Q04` (*Underwriting Scorecard Calibration — Risk Grade vs. Realized Default Rate*).
- **Financial Interpretation:** The gap reflects both **horizon mismatch** (12-month annualized PD scorecard outputs vs. up to 24-month cumulative realized defaults) and **H2 2024 macroeconomic/vintage drift**.
- **Business Implications:** Feeding uncalibrated PD estimates directly into Expected Credit Loss (IFRS 9 / CECL) provisioning or pricing models would systematically under-reserve credit allowances.
- **Recommended Action:** Recalibrate internal scorecard PD-to-Grade mapping on a fixed 12-month default definition and apply an explicit Through-the-Cycle / Macro scalar for lifetime ECL provisioning.
- **Suggested Monitoring KPI:** Scorecard Gini / ROC-AUC, Population Stability Index (PSI), and Predicted-vs-Realized 12-Month Default Calibration Ratio by Risk Grade.

---

### Finding 12 — Multi-Loan Borrower Stacking Nearly Doubles Ever-Default Probability Across Households
- **Observed Trend:** Borrowers holding multiple facilities with CredScope carry dramatically higher consolidated balances and significantly higher household-level probability of defaulting on at least one loan.
- **Supporting Figures:** Single-loan borrowers (`4,968` customers, average exposure `$13,970`) show a **14.43%** borrower ever-default rate. Two-loan borrowers (`1,852` customers, `$53.75M` combined open principal, average exposure `$29,025`) climb to **20.90%**, and `3+ Loan` borrowers (`421` customers, `$18.92M` open principal, average exposure **`$44,945`**) reach **25.18%** — despite carrying *higher* average bureau credit scores (`702.6` vs. `680.4` for 1-loan borrowers!).
- **Relevant SQL Query:** `Q34` (*Single-Loan vs. Multi-Loan Borrower Stacking & Contagion Analysis*) & `Q05` (*First-Time vs. Repeat Applicant Analysis*).
- **Financial Interpretation:** Even after accounting for multiple independent default opportunities per household, stacking loans substantially amplifies aggregate customer-level exposure (`3.2×` single-loan average) and signals unobserved total debt burden if internal existing balances are not rigorously re-underwritten.
- **Business Implications:** `$72.68M` (**51.2%** of open portfolio principal!) sits with borrowers holding 2 or more CredScope facilities, making customer-level aggregate exposure limits critical.
- **Recommended Action:** Enforce consolidated **Customer Aggregate Exposure Caps** and require full fresh DTI recalculation (incorporating all existing internal monthly installments plus satisfactory 6-month seasoning on prior CredScope loans) before funding any second or third facility.
- **Suggested Monitoring KPI:** Share of Open Principal Held by Multi-Loan Borrowers (`2+ Loans`) and Customer-Level Consolidated Default Rate.

---

### Finding 13 — Voluntary Prepayments Concentrate Heavily in Super-Prime Borrowers, Creating Yield Compression Risk
- **Observed Trend:** Voluntary early payoffs (`Prepayment` transactions totaling `$11.02M`, or `9.04%` of all cash collected) are overwhelmingly concentrated among CredScope's highest-credit-quality borrowers.
- **Supporting Figures:** **10.79%** of **Super-Prime** loans (`248` of `2,299`, avg loan `$27,566`) and **5.62%** of **Prime** loans (`242` of `4,306`) prepaid early, compared to just **1.17%** of **Near-Prime** (`35` loans) and **0.74%** of **Subprime** (`3` loans).
- **Relevant SQL Query:** `Q16` (*Voluntary Prepayment Profile by Credit Tier*) & `Q14` (*Payment Transaction Breakdown*).
- **Financial Interpretation:** High-credit borrowers have superior liquidity and external refinancing options, exiting the loan book early and shortening interest-earning asset duration, whereas higher-risk Near-Prime/Subprime accounts remain on balance sheet longer (classic **adverse portfolio retention**).
- **Business Implications:** Over time, differential prepayment causes the surviving seasoned portfolio mix to drift downward in average credit quality even without new risky originations.
- **Recommended Action:** Track **Conditional Prepayment Rate (CPR)** by credit tier in Asset-Liability Management (ALM) yield forecasts and introduce targeted retention/cross-sell offers (e.g., preferred-rate secured Auto or Home Improvement upgrades) for high-performing Super-Prime customers approaching payoff.
- **Suggested Monitoring KPI:** Annualized Conditional Prepayment Rate (CPR %) by Credit Tier and Surviving Portfolio Average Credit Score Drift.

---

### Finding 14 — Auto-Debit ACH Anchors On-Time Collection Discipline, While Manual Channels Exhibit Elevated Delinquency Friction
- **Observed Trend:** Payment channel choice strongly differentiates timely installment execution, with Auto-Debit ACH generating the largest share of on-time scheduled collections while manual payment channels correlate with higher lateness and overdue friction.
- **Supporting Figures:** `Scheduled` on-time payments via **Auto-Debit ACH** generated **`$42.64M`** (`50,438` transactions, **34.98%** of all cash collected with `0.0` days late), followed by `Online Portal` (`$20.76M`), `Mobile App` (`$16.56M`), and `Bank Transfer` (`$8.36M`). Across all `Late` transactions (`$14.49M` total cash, `$339,450` in late fees), average delay exceeds **12.4 days**, while portfolio-wide overdue installments stand at **11.88%** (rising to **17.62%** in `SMB Working Capital` and **13.99%** in `Debt Consolidation`).
- **Relevant SQL Query:** `Q14` (*Payment Transaction Breakdown by Type & Channel*), `Q13` (*Collection Efficiency by Product*), and `Q15` (*Monthly Payment Delay Severity*).
- **Financial Interpretation:** Automated payment rails eliminate forgetfulness and operational payment friction, preserving cash-collection predictability and lowering servicing cost per installment.
- **Business Implications:** Improving Auto-Debit ACH enrollment among newly originated Near-Prime and SMB accounts provides a low-friction operational lever to strengthen monthly collection efficiency.
- **Recommended Action:** Make Auto-Debit ACH the default opt-out repayment rail during digital onboarding (paired with transparent 3-day pre-debit balance notifications and flexible due-date alignment to borrower paydays).
- **Suggested Monitoring KPI:** Auto-Debit ACH Enrollment Share at Origination (%), On-Time Installment Rate (%), and Monthly `Late / Partial` Transaction Share (%).

---

## Methodological Limitations, Governance & Analytical Caveats

1. **Synthetic Data & Simulated Outcomes:** Every figure in this report derives from CredScope's synthetic dataset (`RANDOM_SEED = 20251231`). While calibrated to realistic retail and small-business lending relationships (amortization math, credit-tier risk gradients, collateralized recoveries, vintage dynamics), findings represent simulated analytical demonstrations rather than empirical observations from a live financial institution.
2. **Correlation Is Not Causation:** Statistical associations documented across SQL queries and Python hypothesis tests (`Chi-square`, `Mann-Whitney U`, `Spearman rank correlation`) demonstrate predictive and descriptive co-movement—**not proven causal mechanisms**. For example:
   - Higher contract `interest_rate` correlates strongly with default primarily because underwriting assigns higher APRs to riskier borrowers (risk-based pricing selection), not solely because higher payments cause distress.
   - Longer `tenure_months` associates with elevated default both through slower amortization and borrower self-selection for lower monthly payments.
   - Higher `Auto-Debit ACH` on-time rates reflect both automation convenience and self-selection by financially organized borrowers.
3. **No Fabricated Financial Savings Projections:** In strict adherence to analytical integrity, this report intentionally avoids inventing speculative dollar savings, projected loss-reduction percentages, or unverified ROI claims from recommended policy adjustments. Any underwriting cutoff, DTI ceiling, or collections workflow change should be evaluated via controlled champion-challenger A/B testing or historical swap-set backtesting prior to full rollout.
4. **Right-Censoring of Newer Cohorts:** Originations from `2025-Q1` and `2025-Q2` have seasoned only 6–11 Months on Book as of `2025-12-31`. Point-in-time cumulative default rates for 2025 cohorts are naturally lower than fully matured 2024 cohorts; all cross-cohort comparisons therefore rely on **equal-seasoning MOB checkpoints** (`Q24`, `Q25`).
5. **Gross Contractual Principal Basis:** Outstanding principal and PAR 90 reflect unpaid contractual principal prior to accounting charge-off write-downs (`AS_OF_DATE = 2025-12-31`), ensuring full auditability of non-performing exposure and collections recoveries.

# Rate and moisture rules checked against official documents (task P4)

Read on **3 Dec 2026**. This answers the seven claims R1 to R7 of task P4 in `docs/OWNER_SIDE_PROMPTS.md`. No code or setting was changed. The proposed change to `saakshi/config.py`, `docs/RULES.md` and four tests is at the end as two diffs. It has **not** been applied.

## Result

1. **The three rates are official and match the repository.** Wheat Rs 2,585 (RMS 2026-27), wheat Rs 2,610 (RMS 2027-28) and paddy Rs 2,441 common grade (KMS 2026-27, Grade A Rs 2,461) are each in a Press Information Bureau (PIB) release of the Cabinet decision.
2. **The paddy moisture limit is official.** 17% is in the Government of India letter of 17 Aug 2026 for KMS 2026-27. The schedule lists no value cut and no reject level for paddy. It was read in the copy sent out by the Odisha Food, Supplies and Consumer Welfare Department (hosted on `foododisha.in`, not a `.gov.in` site), because the original listing could not be opened.
3. **The wheat moisture rule for 2026-27 was not found.** The specification for RMS 2024-25 was read in two official documents. The 12% limit, the 14% reject level and the cut sizes (1% and 2%) match the repository. The handbook's wording of the 2% band overlaps the 1% band, so the repository's reading (over 13% and up to 14%) is an interpretation.
4. **No relaxation of moisture limits or cuts was found** for wheat or paddy in Punjab or Haryana for 2026-27. The one relaxation found (Punjab and Chandigarh, 17 Apr 2026) concerned lustre and shrivelled and broken grains, and it is known only from news reports.
5. **No official end date for 2026 paddy buying was found.** The latest 2026 figure is from 6 Nov. Wheat buying starts about 1 April. In December neither crop is probably being bought in these mandis. That is an inference, and which crop the demo must use is a question for the organisers.
6. **One decision for you:** apply the proposed patch before the freeze (P7) or leave the rows as they are. The patch flips four flags in `RULE_ROWS` (three `verified`, one `moisture_verified`), rewrites the source text, adds the official links to the `/facts` page and changes four test assertions that assume nothing is verified. Both test environments pass with it (see "Proposed change").

## How to read this

- **Status words** are the ones P4 defines. VERIFIED: an official document says it and I read it. PARTLY: some of it is supported. NOT FOUND: no official document found. CONTRADICTED: an official document disagrees (none).
- **Official** means the Press Information Bureau, the Department of Food and Public Distribution (DFPD), the Food Corporation of India (FCI). News reports are only listed as corroboration, and are labelled news.
- **Quotes** are at most 25 words. A PIB release is a web page, so it has no page number. A PDF page number is the page of the PDF file, unless it says "printed".
- **Not opened** means my reader was refused or the certificate check failed. I did not work around either, and I did not summarise a page I could not read.

## Status of each claim

| # | Claim | Status | Official document read | What must change in the repository |
|---|---|---|---|---|
| R1 | Wheat MSP RMS 2026-27 is Rs 2,585 | **VERIFIED** (rate). The season start date is not stated. | PIB release, PRID 2173566, posted 1 Oct 2025 | `verified=True`; rate source cites the release; `effective_from` stays an assumption |
| R2 | Wheat MSP RMS 2027-28 is Rs 2,610 | **VERIFIED** (rate). The season start date is not stated. | PIB release, PRID 2316941, posted 30 Sep 2026 | same as R1 |
| R3 | Paddy MSP KMS 2026-27: common Rs 2,441, Grade A Rs 2,461 | **VERIFIED** (both rates). The season start date is not stated. | PIB release, PRID 2260617, posted 13 May 2026 | `verified=True` for the common row; Grade A is still not modelled |
| R4 | Wheat moisture in the specification for the latest season | **PARTLY.** RMS 2026-27 letter NOT FOUND. RMS 2024-25 verified in two documents. | FCI circular forwarding DFPD letter 8-1/2022-S&I of 15.02.2024; DFPD Handbook of Quality Control V24.01 | numbers unchanged; source text now names both documents; `moisture_verified` stays False |
| R5 | Paddy moisture KMS 2026-27: 17%, any cut, any reject level | **VERIFIED** for the limit. No cut and no reject level are listed. Read in a state-hosted copy. | DFPD letter F. No. 8-1/2022-S&I (E-381310) of 17.08.2026 | `moisture_verified=True` for paddy; source text names the letter |
| R6 | State relaxations for 2026-27 that change moisture | **NOT FOUND** for moisture. A relaxation of other limits is known from news only. | none (notification not opened) | nothing; keep the gap in `docs/RULES.md` |
| R7 | Which crop is bought in Punjab and Haryana in December 2026, and until when | **NOT FOUND** (no official notice). Season context from news. | PIB, 6 Mar 2026, for the wheat target only | nothing in code; question for the organisers |

## Evidence, one claim at a time

### R1. Wheat MSP, RMS 2026-27: VERIFIED

- **Document:** PIB, Cabinet Committee on Economic Affairs, "Cabinet approves Minimum Support Prices (MSP) for Rabi Crops for Marketing Season 2026-27", PRID 2173566, posted 01 Oct 2025 3:31 PM.
- **URL:** https://www.pib.gov.in/PressReleasePage.aspx?PRID=2173566 (read 3 Dec 2026)
- **Quote:** "approved the increase in the Minimum Support Prices (MSP) for all mandated Rabi Crops for Marketing Season 2026-27"
- **Table row (columns: MSP 2026-27, cost of production, margin over cost %, MSP 2025-26, increase):** Wheat | 2585 | 1239 | 109 | 2425 | 160
- **Finding:** Rs 2,585 a quintal, Rs 160 above Rs 2,425. This matches `reference_rate` and `notified_on="2025-10-01"`.
- **Not in the release:** the date the marketing season starts. A news extract says wheat buying began on 1 April 2026 in Punjab and Madhya Pradesh. That supports `effective_from="2026-04-01"` but does not verify it.

### R2. Wheat MSP, RMS 2027-28: VERIFIED

- **Document:** PIB, "Cabinet approves Minimum Support Prices (MSP) for Rabi Crops for Marketing Season 2027-28", PRID 2316941, posted 30 Sep 2026 3:06 PM.
- **URL:** https://www.pib.gov.in/PressReleasePage.aspx?PRID=2316941 (read 3 Dec 2026)
- **Quote:** "approved the increase in the Minimum Support Prices (MSP) for all mandated Rabi Crops for Marketing Season 2027-28"
- **Table row:** Wheat | 2610 | 1264 | 106 | 2585 | 25
- **Finding:** Rs 2,610 a quintal, Rs 25 above Rs 2,585. This matches `reference_rate` and `notified_on="2026-09-30"`. The start date (1 Apr 2027) is not in the release.

### R3. Paddy MSP, KMS 2026-27: VERIFIED

- **Document:** PIB, "Cabinet approves Minimum Support Prices (MSP) for Kharif Crops for Marketing Season 2026-27", PRID 2260617, posted 13 May 2026 3:23 PM.
- **URL:** https://www.pib.gov.in/PressReleasePage.aspx?PRID=2260617 (read 3 Dec 2026)
- **Quote:** "approved the increase in the Minimum Support Prices (MSP) for 14 Kharif Crops for Marketing Season 2026-27"
- **Table rows (MSP 2026-27, cost, margin %, MSP 2025-26):** Paddy Common | 2441 | 1627 | 50 | 2369. Paddy Grade A | 2461 | - | - | 2389. The release says cost data are not compiled separately for Grade A.
- **Finding:** common Rs 2,441 and Grade A Rs 2,461, each Rs 72 above the previous year. This matches the repository's rate and `notified_on="2026-05-13"`. Grade A is verified but not modelled: the engine has no grade field. The start date (1 Oct 2026) is not in the release.

### R4. Wheat moisture: PARTLY

- **RMS 2026-27 letter: NOT FOUND.** The Department's archive of uniform specifications (`igmri.dfpd.gov.in`) failed the certificate check from this container and returned HTTP 503 to the fetch agent. The FCI home page opens but lists no circulars in the page returned, and the two DFPD pages I saved link to no specification files. Web searches found only older letters on the same archive (RMS 2017-18 to 2021-22) and news. The letter series is **F. No. 8-1/2022-S&I**, the series of the 2024-25 wheat letter and of the 2026-27 paddy letter, so the 2026-27 wheat letter can be asked for by that number.
- **Document 1 (RMS 2024-25):** FCI HQ circular QC011(11)/1/2024-QC (file I/957964/2024), "Uniform specifications of Wheat for Rabi Marketing Season (RMS) 2024-25", forwarding Ministry of CAF&PD letter No. 8-1/2022-S&I dated 15.02.2024. The circular's own date is a blank template field; the PDF was modified on 19 Feb 2024.
  - URL: https://fci.gov.in/admin/storage/ckeditor/RMS_Wheat_2024-25_1708341857.pdf (read 3 Dec 2026)
  - PDF page 5, "Uniform specification for Indian wheat of all varieties for Rabi Marketing Season 2024-2025", NOTE 1. Quote, checked on the page image: "Moisture in excess of 12% and up to 14% will be discounted at full value." The same note says stocks over 14% are rejected.
- **Document 2 (RMS 2024-25 cut sizes):** DFPD, Storage and Research Division, "Handbook of Quality Control V 24.01", dated 27.06.2024.
  - URL: https://dfpd.gov.in/WriteReadData/CircularManagement/5ae5f7d7-2863-478e-ac84-3186b799b0c3_Handbook%20SR%20Division%20DFPD%20V24.01%20dt%2027.06.2024.pdf (read 3 Dec 2026)
  - Printed pp. 13 and 14 (PDF pp. 14 and 15), "Uniform Specification of Indian Wheat (All Varieties) For Rabi Marketing Season (RMS 2024-25)": moisture content 12.00. Quote: "procured with a value cut of 1% on full value of MSP (1/100 x 1 x MSP)", for moisture "over 12% and up to 13%". The next band: "value cut of 2% on full value of MSP", for "over 12% and up to 14%". Stocks over 14% "are to be rejected".
- **Finding:** the repository's 12% limit, 14% reject level and 1% and 2% cuts are what these two documents say for **RMS 2024-25**. The cut sizes were earlier taken from a search summary; they are now read in the original. Whether the same text applies to RMS 2026-27 is unknown. The news reports of the 17 Apr 2026 relaxation list no change to moisture (R6).
- **What must change:** the numbers stay. The source text should name both documents and say the 2026-27 letter was not found. `moisture_verified` stays False for wheat.

### R5. Paddy moisture, KMS 2026-27: VERIFIED for the limit

- **Document:** Government of India, Ministry of Consumer Affairs, Food and Public Distribution, DFPD, letter F. No. 8-1/2022-S&I (E-381310), Krishi Bhawan, New Delhi, dated 17.08.2026, signed by the Joint Commissioner (S&R): "Uniform specifications of paddy, rice, coarse grains and 06 minor millets for Kharif Marketing Season (KMS) 2026-27 for central pool procurement". It carries the received stamp of the Odisha Food Supplies and Consumer Welfare Department (17 Aug 2026).
- **Where it was read:** the copy sent out by that Odisha department, https://www.foododisha.in/Download/uniform-specification-of-paddy-rice-and-coarse-grains.pdf (read 3 Dec 2026). Odisha's own covering circular has no legible date in the scan (File No. 09661900072016). The file is that department's own circular and the host appears to be its site, but it is not a `.gov.in` site, so the label is "read in a state-hosted copy of a Government of India letter". The original on the DFPD or IGMRI site was not opened.
- **Quote, PDF page 4:** "these specifications will continue to be applicable unless otherwise communicated by the Government of India"
- **PDF page 6** (checked on the page image): "Uniform specification of all varieties of paddy (Kharif Marketing Season 2026-2027)", schedule of specification, item 5, **moisture content 17.0** (maximum limit, %). The schedule has no value cut and no reject level for paddy.
- **Corroboration:** the DFPD Handbook V24.01, printed p. 15 (PDF p. 16), has the same limit (17.0, no cut) for KMS 2023-24.
- **Not paddy:** PDF page 7, the rice schedule note, allows rice up to 15% moisture with a value cut between 14 and 15%. That is rice and is not modelled.
- **What must change:** `moisture_verified=True` for paddy; the source text names the letter. The prototype's policy (any moisture over 17% goes to a supervisor) is a prototype choice and is unchanged.

### R6. State relaxations for 2026-27: NOT FOUND for moisture

- **Wheat, Punjab and Chandigarh, 17 Apr 2026 (news only):** GKToday, "Centre relaxes wheat procurement specifications for Punjab and Chandigarh for RMS 2026-27", opened 3 Dec 2026: "On 17 April 2026, the Union government approved relaxed wheat procurement specifications for the central pool". The relaxation allows "up to 70% lustre loss and up to 15% shrivelled and broken grains", with damaged and slightly damaged grains together still capped at 6%, and the stock stacked and accounted for separately. Rural Voice (opened 3 Dec 2026) says the same, attributes it to an official notification of the Ministry, and adds that "Farmers of Rajasthan and Haryana have already been given such relaxation." Neither report lists moisture among the relaxed limits.
- **The notification itself was not found or opened.** The PTI copy on `theweek.in` and a Business Standard report were refused (HTTP 403), so they are not opened. No PIB release for it was found.
- **Paddy, 2026-27:** no relaxation of moisture, and none of any other limit, was found. The 2025-26 relaxation for paddy in Punjab and Chandigarh concerned damaged grains (5% to 10%), with no value cut (news, search extract).
- **What must change:** nothing. `docs/RULES.md` keeps the gap, with the date and the "notification not opened" caveat.

### R7. Crop and dates in December 2026: NOT FOUND

- **Official:** PIB, 6 Mar 2026, PRID 2236215, opened 3 Dec 2026: "the estimates for wheat procurement for the ensuing RMS 2026-27 have been fixed at 303 LMT". This is the only official season fact found.
- **Paddy (news; the page returned "Access Denied", so only the search extract was seen):** a PTI report of 6 Nov 2026 (the date is in its address) quotes the Punjab minister that "paddy arrival and procurement in the state's 'mandis' have crossed a record 150 lakh metric tonnes (LMT)". I found no dated 2026 figure for Haryana: the extracts carried only the crawler's date.
- **No 2026 closing notice was found for either state.** Older reports (2017, 2023) have paddy buying running to the end of November. The wheat season opens about 1 April.
- **Inference, not a finding:** in December 2026 neither crop is probably being bought in the mandis of Punjab and Haryana. The default rules use wheat RMS 2026-27 (`RULES_PINNED_ON` is 1 Dec 2026, so `rules_on` picks that row). The demo should say which season it shows. Question 1 for the organisers below.

## Where sources disagree or are unclear

1. **The 2% band in the handbook overlaps the 1% band.** The handbook says 1% for "over 12% and up to 13%" and 2% for "over 12% and up to 14%". Read literally, 12.5% fits both. The repository reads the second band as over 13% and up to 14% (`moisture_cut_bands=((13, 1), (14, 2))`), which is the only reading under which each band applies to some moisture value (if the 2% band started at 12%, the 1% band would never apply). I trust that reading, but it is an interpretation until FCI or a purchase centre confirms it.
2. **The FCI circular and the handbook word the cut differently.** The circular says moisture over 12% and up to 14% "will be discounted at full value" and gives no sizes. The handbook gives 1% and 2% of the MSP. They do not contradict each other, but only the handbook gives numbers.
3. **Season start dates are assumptions.** None of the three releases gives them. The table keeps 1 Apr (wheat) and 1 Oct (paddy), the usual starts, and now says so.
4. **The paddy letter was read in a state-hosted copy.** I trust it as a copy of the Government of India letter (letter number, date, signature, received stamp). If you want the strict test (a `.gov.in` host only), set paddy's `moisture_verified` to False in the patch; two assertions in `tests/test_fmt_rules.py` change with it.

## What could not be opened

| Page | What happened |
|---|---|
| `igmri.dfpd.gov.in` (uniform specifications archive) | certificate check failed from this container (not bypassed); the fetch agent got HTTP 503 |
| `theweek.in` (PTI report of 17 Apr 2026; PTI report of 6 Nov 2026) | HTTP 403 for the first; an "Access Denied" page for the second |
| `business-standard.com` (wheat buying fell 69%, 15 Apr 2026) | HTTP 403 |
| Scribd copy of a 2026-27 wheat specification | behind a login, and not an official source |
| An official notification of the 17 Apr 2026 relaxation | not found |

## Proposed change (not applied)

**What it does.**

- `saakshi/config.py`: `verified=True` on all three rows; `moisture_verified=True` on the paddy row only; the source texts now name the documents above, the date read and what was not in them; the wheat moisture text names the handbook overlap.
- `docs/RULES.md`: the same facts, with PIB links, "assumed" next to the start dates, and the paddy and wheat moisture rows rewritten.
- Four tests that assumed "nothing is verified" (diff B), and the `/facts` page gains the official links (`FACTS_RATE_LINKS`, `FACTS_MOISTURE_LINKS`).

**What I ran.** I applied both diffs to a scratch copy of `main` (commit `59ce74c`) and ran the whole suite in both environments: 638 passed with the development tools, 610 passed in the environment that matches the deployed SDK (which skips `tests/test_supervisor_agent.py`). `git apply --check` accepts both diffs on the working tree.

**Before you apply it.**

- `saakshi/config.py` is frozen after the P7 tag. Apply this **before** P7.
- It changes what the live site shows (rates "Verified" on `/facts`) only after a redeploy.
- These words stay as they are (not in the diffs) and become conservative or stale once the rows are verified. Change them if you want the wording to match: `web/index.html` line 22 and the `/api/config` note in `saakshi/server.py` (both say the reference rate is "illustrative and unverified"), `README.md` line 121, `PROJECT_STATUS.md` lines 25, 84, 246 and 273, and `docs/CODING_AGENT_PROMPTS.md` line 35.
- The season start dates stay assumptions, and the wheat moisture rule stays unverified for 2026-27.

**Diff A: the rules table and its documentation** (`saakshi/config.py`, `docs/RULES.md`)

````diff
--- a/saakshi/config.py
+++ b/saakshi/config.py
@@ -1,8 +1,10 @@
 """Configuration for the Saakshi prototype.
 
-Every rule value here is an ILLUSTRATIVE DEFAULT. The reference rates and moisture limits come from news reports and from
-FCI / DFPD documents that were read in part (see docs/RULES.md for each row, its source and what was not verified) and must be
-replaced with the official notification before any real use. Rules are configuration, never logic.
+The reference rates were read in the Press Information Bureau releases of the Cabinet decisions, and the paddy moisture limit in
+the DFPD letter of 17.08.2026. The wheat moisture rule comes from the RMS 2024-25 specification (the 2026-27 letter was not found)
+and is still an ILLUSTRATIVE DEFAULT. docs/RULES.md and docs/research_notes/rules_verification_2026-12-03.md say what was read, when,
+and what was not. Replace anything marked unverified with the official notification before any real use. Rules are configuration,
+never logic.
 """
 from __future__ import annotations
 
@@ -109,13 +111,15 @@
     return v
 
 
-# Wheat moisture (FCI uniform specification for RMS 2024-25, DFPD letter of 15.02.2024, the latest found; the 2026-27 letter was not):
-# up to 12% at the full rate, over 12% and up to 14% accepted with a value cut, over 14% rejected. The cut sizes (1% to 13%, 2% to 14%)
-# are from a search summary of the DFPD quality-control handbook (V24.01), NOT read in the original: illustrative.
+# Wheat moisture (uniform specification for RMS 2024-25, the latest one opened; the 2026-27 letter was not found). Read on 3 Dec 2026 in
+# the FCI circular forwarding DFPD letter 8-1/2022-S&I of 15.02.2024 (p. 5: over 12% and up to 14% discounted, over 14% rejected) and in
+# the DFPD Handbook of Quality Control V24.01 (printed pp. 13-14: value cut of 1% of the MSP over 12% and up to 13%, 2% over 12% and up
+# to 14%, over 14% rejected). The handbook's second band overlaps the first; this table reads it as over 13% and up to 14%.
 _WHEAT_MOISTURE_SOURCE = (
-    "FCI wheat specification for RMS 2024-25 (DFPD letter 8-1/2022-S&I, 15.02.2024): moisture up to 12% accepted, over 12% and up to 14% "
-    "accepted with a value cut, over 14% rejected. The cut sizes (1% of the rate up to 13%, 2% up to 14%) come from a search summary of "
-    "the DFPD quality-control handbook and were not checked in the original. The 2026-27 letter was not found. Illustrative."
+    "Wheat specification for RMS 2024-25, read on 3 Dec 2026 in the FCI circular forwarding DFPD letter 8-1/2022-S&I of 15.02.2024 and in the "
+    "DFPD Handbook of Quality Control V24.01 (printed pp. 13-14): moisture up to 12% accepted; a value cut of 1% of the MSP over 12% and up "
+    "to 13%, 2% up to 14%; over 14% rejected. The handbook words the 2% band as 'over 12% and up to 14%', which overlaps the 1% band; this "
+    "table reads it as over 13% and up to 14%. The RMS 2026-27 letter was not found, so this is not verified for 2026-27. Illustrative."
 )
 
 # Every known rate row, with the day it starts. rules_on(day) picks the row in force. To add a season, add a row; nothing else changes.
@@ -123,33 +127,39 @@
     CropRule(
         crop="wheat", season="RMS 2026-27", reference_rate=Decimal("2585"), moisture_limit=Decimal("12"),
         rate_source=(
-            "News reports of the Union Cabinet decision of 1 Oct 2025: wheat MSP Rs 2,585 per quintal for RMS 2026-27 (Rs 160 above Rs 2,425). "
-            "NOT checked against the official notification."
+            "PIB release 'Cabinet approves Minimum Support Prices (MSP) for Rabi Crops for Marketing Season 2026-27' (PRID 2173566, posted "
+            "1 Oct 2025), read on 3 Dec 2026: wheat MSP Rs 2,585 per quintal (previous Rs 2,425, up Rs 160). The release does not give the "
+            "date the season starts; effective_from is the assumed start of the marketing season."
         ),
-        verified=False, moisture_reject=Decimal("14"), moisture_cut_bands=((Decimal("13"), Decimal("1")), (Decimal("14"), Decimal("2"))),
+        verified=True, moisture_reject=Decimal("14"), moisture_cut_bands=((Decimal("13"), Decimal("1")), (Decimal("14"), Decimal("2"))),
         moisture_source=_WHEAT_MOISTURE_SOURCE, moisture_verified=False, effective_from="2026-04-01", notified_on="2025-10-01",
     ),
     CropRule(
         crop="wheat", season="RMS 2027-28", reference_rate=Decimal("2610"), moisture_limit=Decimal("12"),
         rate_source=(
-            "News reports of the Union Cabinet decision of 30 Sep 2026: wheat MSP Rs 2,610 per quintal for RMS 2027-28 (applies from 1 Apr 2027). "
-            "NOT checked against the official notification."
+            "PIB release 'Cabinet approves Minimum Support Prices (MSP) for Rabi Crops for Marketing Season 2027-28' (PRID 2316941, posted "
+            "30 Sep 2026), read on 3 Dec 2026: wheat MSP Rs 2,610 per quintal (previous Rs 2,585, up Rs 25). The release does not give the "
+            "date the season starts; effective_from is the assumed start of the marketing season."
         ),
-        verified=False, moisture_reject=Decimal("14"), moisture_cut_bands=((Decimal("13"), Decimal("1")), (Decimal("14"), Decimal("2"))),
+        verified=True, moisture_reject=Decimal("14"), moisture_cut_bands=((Decimal("13"), Decimal("1")), (Decimal("14"), Decimal("2"))),
         moisture_source=_WHEAT_MOISTURE_SOURCE, moisture_verified=False, effective_from="2027-04-01", notified_on="2026-09-30",
     ),
     CropRule(
         crop="paddy", season="KMS 2026-27 (common)", reference_rate=Decimal("2441"), moisture_limit=Decimal("17"),
         rate_source=(
-            "News reports of the Union Cabinet decision of 13 May 2026: paddy MSP, common grade Rs 2,441 per quintal for KMS 2026-27 "
-            "(Grade A Rs 2,461, which this prototype does not model). NOT checked against the official notification."
+            "PIB release 'Cabinet approves Minimum Support Prices (MSP) for Kharif Crops for Marketing Season 2026-27' (PRID 2260617, posted "
+            "13 May 2026), read on 3 Dec 2026: paddy MSP, common grade Rs 2,441 per quintal (previous Rs 2,369, up Rs 72); Grade A Rs 2,461, "
+            "which this prototype does not model. The release does not give the date the season starts; effective_from is the assumed start "
+            "of the marketing season."
         ),
-        verified=False,
+        verified=True,
         moisture_source=(
-            "17% is the paddy limit in a Telangana training deck, a reported Lok Sabha answer of 11 Feb 2026 and Punjab mandi officials. No official "
-            "KMS 2026-27 specification was read. No reject level or value-cut table for paddy was found, so any moisture over 17% goes to a supervisor."
+            "DFPD letter F. No. 8-1/2022-S&I (E-381310) of 17.08.2026, 'Uniform specification of all varieties of paddy (Kharif Marketing "
+            "Season 2026-2027)', item 5: moisture content 17.0 (maximum). Read on 3 Dec 2026 in the copy sent out by the Odisha Food Supplies "
+            "and Consumer Welfare Department (page 6 of its PDF). The schedule gives no value cut and no reject level for paddy, so any "
+            "moisture over 17% goes to a supervisor."
         ),
-        moisture_verified=False, effective_from="2026-10-01", notified_on="2026-05-13",
+        moisture_verified=True, effective_from="2026-10-01", notified_on="2026-05-13",
     ),
 )
 
--- a/docs/RULES.md
+++ b/docs/RULES.md
@@ -2,17 +2,17 @@
 
 What the rule engine is configured with, where each number came from, and what has **not** been checked. Last updated 3 Dec 2026.
 
-**Every row is illustrative.** None of them has been checked against the official notification. Before any real use, replace each row from the official letter and set `verified` (and `moisture_verified`) to true. The code is in `saakshi/config.py` (`RULE_ROWS`) and `saakshi/rules.py`.
+**What was checked on 3 Dec 2026.** The three rates were read in the Press Information Bureau (PIB) releases of the Cabinet decisions (`verified`). The paddy moisture limit was read in the Government of India letter of 17 Aug 2026 (`moisture_verified`). **The wheat moisture rule is still illustrative**: the 2026-27 specification was not found, and the figures come from the RMS 2024-25 documents. The season start dates are assumed, not read. Quotes, page numbers and what could not be opened are in `docs/research_notes/rules_verification_2026-12-03.md`. The code is in `saakshi/config.py` (`RULE_ROWS`) and `saakshi/rules.py`.
 
 ## Rate rows
 
 | Crop | Season | Reference rate (Rs per quintal) | Starts | Decided | Status |
 |---|---|---|---|---|---|
-| wheat | RMS 2026-27 | 2,585 | 1 Apr 2026 | Cabinet, 1 Oct 2025 | News reports; official notification not read |
-| wheat | RMS 2027-28 | 2,610 | 1 Apr 2027 | Cabinet, 30 Sep 2026 | News reports; official notification not read |
-| paddy | KMS 2026-27, common grade | 2,441 | 1 Oct 2026 | Cabinet, 13 May 2026 | News reports; official notification not read |
+| wheat | RMS 2026-27 | 2,585 | 1 Apr 2026 (assumed) | Cabinet, 1 Oct 2025 | Verified: PIB release, PRID 2173566, read 3 Dec 2026 |
+| wheat | RMS 2027-28 | 2,610 | 1 Apr 2027 (assumed) | Cabinet, 30 Sep 2026 | Verified: PIB release, PRID 2316941, read 3 Dec 2026 |
+| paddy | KMS 2026-27, common grade | 2,441 | 1 Oct 2026 (assumed) | Cabinet, 13 May 2026 | Verified: PIB release, PRID 2260617, read 3 Dec 2026 |
 
-Sources: wheat 2026-27 ([The Week/PTI, 1 Oct 2025](https://www.theweek.in/wire-updates/business/2025/10/01/del79-cab-wheat-msp.html), [Tribune](https://www.tribuneindia.com/news/india/govt-raises-wheat-msp-by-6-59-to-rs-2585-per-quintal-for-2026-27)); wheat 2027-28 ([DD News](https://ddnews.gov.in/en/cabinet-approves-msp-hike-for-all-rabi-crops-for-2027-28-marketing-season/)); paddy ([AIR, 13 May 2026](https://www.newsonair.gov.in/cabinet-approves-msp-for-kharif-crops-for-2026-27-season/), [Daily Pioneer, 14 May 2026](https://dailypioneer.com/business/govt-hikes-paddy-msp-by-rs-72-to-rs-2441-qtl-sunflower-seed-sees-steepest-rise-at-rs-622)).
+Sources: wheat 2026-27 ([PIB, 1 Oct 2025](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2173566); news: [The Week/PTI](https://www.theweek.in/wire-updates/business/2025/10/01/del79-cab-wheat-msp.html), [Tribune](https://www.tribuneindia.com/news/india/govt-raises-wheat-msp-by-6-59-to-rs-2585-per-quintal-for-2026-27)); wheat 2027-28 ([PIB, 30 Sep 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2316941); news: [DD News](https://ddnews.gov.in/en/cabinet-approves-msp-hike-for-all-rabi-crops-for-2027-28-marketing-season/)); paddy ([PIB, 13 May 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2260617); news: [AIR](https://www.newsonair.gov.in/cabinet-approves-msp-for-kharif-crops-for-2026-27-season/), [Daily Pioneer](https://dailypioneer.com/business/govt-hikes-paddy-msp-by-rs-72-to-rs-2441-qtl-sunflower-seed-sees-steepest-rise-at-rs-622)). The news reports only corroborate. The releases do not say when a marketing season starts, so the `Starts` column is the usual start (1 April for wheat, 1 October for paddy) and is an assumption.
 
 **Which row is used.** The built-in defaults are pinned to 1 Dec 2026 (`RULES_PINNED_ON`), so tests and evaluation do not change with the calendar: wheat 2,585 and paddy 2,441. On 1 Apr 2027 set `SAAKSHI_RULES_DATE=2027-04-01` (or later) on the server to switch wheat to 2,610. A config file passed in `SAAKSHI_CONFIG` that has its own `rules` always wins over both.
 
@@ -22,8 +22,8 @@
 
 | Crop | Taken at the full rate | Taken with a value cut | Rejected | Status |
 |---|---|---|---|---|
-| wheat | up to 12% | over 12% and up to 14%: about 1% of the rate up to 13%, about 2% up to 14% | over 14% | Bands from the FCI wheat specification for RMS 2024-25 (DFPD letter of 15 Feb 2024; [PDF](https://fci.gov.in/admin/storage/ckeditor/RMS_Wheat_2024-25_1708341857.pdf)). The 2026-27 letter was not found. The cut percentages come from a search summary of the DFPD quality-control handbook ([V24.01](https://dfpd.gov.in/WriteReadData/CircularManagement/5ae5f7d7-2863-478e-ac84-3186b799b0c3_Handbook%20SR%20Division%20DFPD%20V24.01%20dt%2027.06.2024.pdf)) and were not read in the original. |
-| paddy | up to 17% | not known | not known | 17% is supported by news of a Lok Sabha answer of 11 Feb 2026 ([Devdiscourse](https://www.devdiscourse.com/article/headlines/3801064-centre-rejects-tamil-nadus-plea-on-paddy-moisture-norms)) and by Punjab mandi officials ([Tribune, 5 Oct 2024](https://www.tribuneindia.com/news/punjab/dont-bring-paddy-with-high-moisture-arhtiyas-warn-farmers)). No 2026-27 specification, reject level or value-cut table was found. |
+| wheat | up to 12% | over 12% and up to 14%: 1% of the rate up to 13%, 2% up to 14% | over 14% | Not verified for 2026-27: that letter was not found. Both documents below are for RMS 2024-25 and were read on 3 Dec 2026. The bands are in the FCI circular forwarding the DFPD letter of 15 Feb 2024 (p. 5; [PDF](https://fci.gov.in/admin/storage/ckeditor/RMS_Wheat_2024-25_1708341857.pdf)). The cut sizes are in the DFPD Handbook of Quality Control ([V24.01](https://dfpd.gov.in/WriteReadData/CircularManagement/5ae5f7d7-2863-478e-ac84-3186b799b0c3_Handbook%20SR%20Division%20DFPD%20V24.01%20dt%2027.06.2024.pdf), printed pp. 13-14). The handbook words the 2% band as "over 12% and up to 14%", which overlaps the 1% band; the table reads it as over 13% and up to 14%. |
+| paddy | up to 17% | none listed | none listed | Verified: DFPD letter F. No. 8-1/2022-S&I (E-381310) of 17 Aug 2026, schedule for paddy, KMS 2026-27, item 5 "Moisture content 17.0" (read on 3 Dec 2026 in the copy sent out by the [Odisha department](https://www.foododisha.in/Download/uniform-specification-of-paddy-rice-and-coarse-grains.pdf), PDF p. 6). The schedule lists no value cut and no reject level for paddy. News of a Lok Sabha answer of 11 Feb 2026 ([Devdiscourse](https://www.devdiscourse.com/article/headlines/3801064-centre-rejects-tamil-nadus-plea-on-paddy-moisture-norms)) and Punjab mandi officials ([Tribune, 5 Oct 2024](https://www.tribuneindia.com/news/punjab/dont-bring-paddy-with-high-moisture-arhtiyas-warn-farmers)) agree. The rice note in the same letter (a cut between 14 and 15%) is for rice, not paddy. |
 
 **What the engine does with it.** Moisture at or under the limit: no flag. Anything above the limit goes to a supervisor, as before. This is a policy choice of the prototype, not a rule from the notification: a formula cut inside the 12 to 14% band could in principle be applied without a supervisor. What changed is what the supervisor sees:
 
@@ -35,9 +35,9 @@
 
 ## Known gaps
 
-- Nothing here is `verified`. The first job before real use is to replace each row from the official notification.
+- Wheat moisture is not verified for 2026-27. The rates and the paddy moisture limit were read in official documents on 3 Dec 2026; the season start dates, any later season and any state-level relaxation still need the same check against the official letter.
 - Real deductions reported in the press ("Rs 100 to 800 below MSP citing high moisture", Tribune, Karnal, Oct 2025) are many times the formula cut (at most about Rs 52 a quintal for wheat at Rs 2,585). Showing the formula cut next to the quoted rate is the point of the flag, but this table is not a claim about what any particular mandi allows.
-- State-level relaxations (for example the April 2026 relaxation for wheat in Punjab, which concerned lustre and shrivelled grain, not moisture) are not modelled.
+- State-level relaxations (for example the relaxation for wheat in Punjab and Chandigarh reported for 17 April 2026, which concerned lustre loss and shrivelled and broken grains, not moisture; the notification itself was not opened) are not modelled.
 - Grade A paddy, other crops (maize, mustard, bajra), and a per-sale reason code for a deduction are not modelled.
 
 ## Changing a row
````

**Diff B: what the change touches** (`saakshi/server.py`, `tests/test_fmt_rules.py`, `tests/test_server.py`, `tests/test_engine.py`)

````diff
--- a/saakshi/server.py
+++ b/saakshi/server.py
@@ -53,13 +53,16 @@
 MAX_PUBLIC_RATE_BUCKETS = 4096
 FACTS_RATE_LINKS = {
     ("wheat", "RMS 2026-27"): (
+        ("PIB release, 1 Oct 2025", "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2173566"),
         ("The Week / PTI report", "https://www.theweek.in/wire-updates/business/2025/10/01/del79-cab-wheat-msp.html"),
         ("Tribune report", "https://www.tribuneindia.com/news/india/govt-raises-wheat-msp-by-6-59-to-rs-2585-per-quintal-for-2026-27"),
     ),
     ("wheat", "RMS 2027-28"): (
+        ("PIB release, 30 Sep 2026", "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2316941"),
         ("DD News report", "https://ddnews.gov.in/en/cabinet-approves-msp-hike-for-all-rabi-crops-for-2027-28-marketing-season/"),
     ),
     ("paddy", "KMS 2026-27 (common)"): (
+        ("PIB release, 13 May 2026", "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2260617"),
         ("Akashvani News report", "https://www.newsonair.gov.in/cabinet-approves-msp-for-kharif-crops-for-2026-27-season/"),
         ("Daily Pioneer report", "https://dailypioneer.com/business/govt-hikes-paddy-msp-by-rs-72-to-rs-2441-qtl-sunflower-seed-sees-steepest-rise-at-rs-622"),
     ),
@@ -70,6 +73,7 @@
         ("DFPD quality-control handbook", "https://dfpd.gov.in/WriteReadData/CircularManagement/5ae5f7d7-2863-478e-ac84-3186b799b0c3_Handbook%20SR%20Division%20DFPD%20V24.01%20dt%2027.06.2024.pdf"),
     ),
     "paddy": (
+        ("DFPD letter of 17 Aug 2026 (Odisha department's copy, PDF)", "https://www.foododisha.in/Download/uniform-specification-of-paddy-rice-and-coarse-grains.pdf"),
         ("Devdiscourse report", "https://www.devdiscourse.com/article/headlines/3801064-centre-rejects-tamil-nadus-plea-on-paddy-moisture-norms"),
         ("Tribune report", "https://www.tribuneindia.com/news/punjab/dont-bring-paddy-with-high-moisture-arhtiyas-warn-farmers"),
     ),
--- a/tests/test_fmt_rules.py
+++ b/tests/test_fmt_rules.py
@@ -190,7 +190,7 @@
 
 def test_paddy_rate_rules():
     p = DEFAULT_RULES["paddy"]
-    assert p.reference_rate == D("2441") and p.moisture_limit == D("17") and p.season.startswith("KMS 2026-27") and not p.verified
+    assert p.reference_rate == D("2441") and p.moisture_limit == D("17") and p.season.startswith("KMS 2026-27") and p.verified and p.moisture_verified
     flags = evaluate_flags(values(crop="paddy", moisture="15", rate="2400", kg="5000"), None, S)
     assert [f.code for f in flags] == [FlagCode.BELOW_REFERENCE_RATE] and flags[0].impact_inr == "2050"  # 41 per quintal x 50 quintals
     assert evaluate_flags(values(crop="paddy", moisture="15", rate="2461"), None, S) == []  # Grade A price is above the common-grade reference
@@ -234,7 +234,9 @@
 def test_rules_are_a_dated_table_and_the_defaults_are_pinned_to_the_demo_month():
     assert {(r.crop, r.season, str(r.reference_rate)) for r in RULE_ROWS} == {
         ("wheat", "RMS 2026-27", "2585"), ("wheat", "RMS 2027-28", "2610"), ("paddy", "KMS 2026-27 (common)", "2441")}
-    assert not any(r.verified or r.moisture_verified for r in RULE_ROWS)  # nothing has been checked against an official letter
+    # Read on 3 Dec 2026 (docs/research_notes/rules_verification_2026-12-03.md): the three rates and the paddy limit are official; wheat moisture is not.
+    assert [(r.crop, r.season, r.verified, r.moisture_verified) for r in RULE_ROWS] == [
+        ("wheat", "RMS 2026-27", True, False), ("wheat", "RMS 2027-28", True, False), ("paddy", "KMS 2026-27 (common)", True, True)]
     assert all(r.rate_source and r.moisture_source and r.notified_on and r.effective_from for r in RULE_ROWS)
     assert sorted(DEFAULT_RULES) == ["paddy", "wheat"] and DEFAULT_RULES["wheat"].reference_rate == D("2585")
     assert rules_on(date(2026, 12, 1))["wheat"].reference_rate == D("2585") and rules_on(date(2027, 3, 31))["wheat"].reference_rate == D("2585")
--- a/tests/test_server.py
+++ b/tests/test_server.py
@@ -49,7 +49,7 @@
     assert client.get("/health").json()["ok"] is True  # Cloud Run reserves /healthz; this one works there
     cfg = client.get("/api/config").json()
     assert cfg["protocol"] == "closed_loop" and cfg["has_api_key"] is False and cfg["fake_live"] is False
-    assert cfg["wheat_reference"]["verified"] is False and "legal record" in cfg["note"] and "happy" in cfg["fake_presets"]
+    assert cfg["wheat_reference"]["verified"] is True and "legal record" in cfg["note"] and "happy" in cfg["fake_presets"]
     st = client.get("/api/state").json()
     assert st["type"] == "snapshot" and st["sales"] == [] and st["audit"]["chain_ok"] is True
 
--- a/tests/test_engine.py
+++ b/tests/test_engine.py
@@ -518,7 +518,7 @@
     r = engine.propose(**{**good, "rate_per_quintal": 2500})
     ref = r.sale_dict["reference"]
     assert ref["rate"] == "2585" and ref["amount_at_reference"] == "135454" and ref["gap_inr"] == "4454" and ref["gap_display"] == "\u20b94,454"
-    assert ref["verified"] is False and "RMS" in ref["season"]
+    assert ref["verified"] is True and "RMS" in ref["season"]
     ok = SaleEngine().propose(**good).sale_dict["reference"]
     assert ok["gap_inr"] == "0" and ok["gap_display"] is None  # at the reference rate there is no gap
     assert SaleEngine().propose(**{**good, "rate_per_quintal": 2700}).sale_dict["reference"]["gap_display"] is None  # above it, none either
````

**To apply:** save each block to a file (for example `p4_a.diff` and `p4_b.diff`) and run `git apply p4_a.diff p4_b.diff` in the repository, then run both test environments. Or ask for "apply P4" and it will be done and tested for you.

## Questions only the organisers or a purchase centre can answer

For the organisers (Hack2skill and Google Cloud):

1. **Which crop and season must the demo show?** In December neither wheat nor paddy is probably being bought in Punjab or Haryana. The default rules use wheat RMS 2026-27 (Rs 2,585). Paddy KMS 2026-27 (Rs 2,441) is also built in. Either is fine technically; the video and the deck should name the season.
2. **Does the demo need to follow one state's rules** (Punjab or Haryana), or is the central pool specification enough?

For a purchase centre, an FCI quality-control office or an arhtiya:

3. **Which wheat moisture bands and cuts apply in RMS 2026-27?** In particular, is the 2% cut for moisture over 13% and up to 14%, or over 12% and up to 14%? Can they share the RMS 2026-27 uniform specification letter (series F. No. 8-1/2022-S&I)?
4. **What is done in practice with paddy above 17%:** a cut, a refusal, or drying first? Was any state instruction issued in 2026?
5. **Is the cut taken on the MSP or on the quoted rate?** The handbook says "on full value of MSP".
6. **When did paddy buying close in 2026** in Punjab and in Haryana, and when does wheat open in 2027?

## Not done

- No code, setting or deployment was changed. The live site still carries the old labels.
- The 2026-27 wheat specification, the notification of the 17 Apr 2026 relaxation and the 2026 season dates remain open.
- Nothing in Hindi or Punjabi was written or checked here. P5 covers that.

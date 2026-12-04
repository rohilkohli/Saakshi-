# The rules table

What the rule engine is configured with, where each number came from, and what has **not** been checked. Last updated 3 Dec 2026.

**What was checked on 3 Dec 2026.** The three rates were read in the Press Information Bureau (PIB) releases of the Cabinet decisions (`verified`). The paddy moisture limit was read in the Government of India letter of 17 Aug 2026 (`moisture_verified`). **The wheat moisture rule is still illustrative**: the 2026-27 specification was not found, and the figures come from the RMS 2024-25 documents. The season start dates are assumed, not read. Quotes, page numbers and what could not be opened are in `docs/research_notes/rules_verification_2026-12-03.md`. The code is in `saakshi/config.py` (`RULE_ROWS`) and `saakshi/rules.py`.

## Rate rows

| Crop | Season | Reference rate (Rs per quintal) | Starts | Decided | Status |
|---|---|---|---|---|---|
| wheat | RMS 2026-27 | 2,585 | 1 Apr 2026 (assumed) | Cabinet, 1 Oct 2025 | Verified: PIB release, PRID 2173566, read 3 Dec 2026 |
| wheat | RMS 2027-28 | 2,610 | 1 Apr 2027 (assumed) | Cabinet, 30 Sep 2026 | Verified: PIB release, PRID 2316941, read 3 Dec 2026 |
| paddy | KMS 2026-27, common grade | 2,441 | 1 Oct 2026 (assumed) | Cabinet, 13 May 2026 | Verified: PIB release, PRID 2260617, read 3 Dec 2026 |

Sources: wheat 2026-27 ([PIB, 1 Oct 2025](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2173566); news: [The Week/PTI](https://www.theweek.in/wire-updates/business/2025/10/01/del79-cab-wheat-msp.html), [Tribune](https://www.tribuneindia.com/news/india/govt-raises-wheat-msp-by-6-59-to-rs-2585-per-quintal-for-2026-27)); wheat 2027-28 ([PIB, 30 Sep 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2316941); news: [DD News](https://ddnews.gov.in/en/cabinet-approves-msp-hike-for-all-rabi-crops-for-2027-28-marketing-season/)); paddy ([PIB, 13 May 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2260617); news: [AIR](https://www.newsonair.gov.in/cabinet-approves-msp-for-kharif-crops-for-2026-27-season/), [Daily Pioneer](https://dailypioneer.com/business/govt-hikes-paddy-msp-by-rs-72-to-rs-2441-qtl-sunflower-seed-sees-steepest-rise-at-rs-622)). The news reports only corroborate. The releases do not say when a marketing season starts, so the `Starts` column is the usual start (1 April for wheat, 1 October for paddy) and is an assumption.

**Which row is used.** The built-in defaults are pinned to 1 Dec 2026 (`RULES_PINNED_ON`), so tests and evaluation do not change with the calendar: wheat 2,585 and paddy 2,441. On 1 Apr 2027 set `SAAKSHI_RULES_DATE=2027-04-01` (or later) on the server to switch wheat to 2,610. A config file passed in `SAAKSHI_CONFIG` that has its own `rules` always wins over both.

**Paddy Grade A (Rs 2,461) is not modelled.** The engine has no grade field, so Grade A paddy is compared with the common-grade rate. A Grade A sale quoted at Rs 2,441 would not be flagged. Adding a grade is on the remaining-work list.

## Moisture is a band, not one number

| Crop | Taken at the full rate | Taken with a value cut | Rejected | Status |
|---|---|---|---|---|
| wheat | up to 12% | over 12% and up to 14%: 1% of the rate up to 13%, 2% up to 14% | over 14% | Not verified for 2026-27: that letter was not found. Both documents below are for RMS 2024-25 and were read on 3 Dec 2026. The bands are in the FCI circular forwarding the DFPD letter of 15 Feb 2024 (p. 5; [PDF](https://fci.gov.in/admin/storage/ckeditor/RMS_Wheat_2024-25_1708341857.pdf)). The cut sizes are in the DFPD Handbook of Quality Control ([V24.01](https://dfpd.gov.in/WriteReadData/CircularManagement/5ae5f7d7-2863-478e-ac84-3186b799b0c3_Handbook%20SR%20Division%20DFPD%20V24.01%20dt%2027.06.2024.pdf), printed pp. 13-14). The handbook words the 2% band as "over 12% and up to 14%", which overlaps the 1% band; the table reads it as over 13% and up to 14%. |
| paddy | up to 17% | none listed | none listed | Verified: DFPD letter F. No. 8-1/2022-S&I (E-381310) of 17 Aug 2026, schedule for paddy, KMS 2026-27, item 5 "Moisture content 17.0" (read on 3 Dec 2026 in the copy sent out by the [Odisha department](https://www.foododisha.in/Download/uniform-specification-of-paddy-rice-and-coarse-grains.pdf), PDF p. 6). The schedule lists no value cut and no reject level for paddy. News of a Lok Sabha answer of 11 Feb 2026 ([Devdiscourse](https://www.devdiscourse.com/article/headlines/3801064-centre-rejects-tamil-nadus-plea-on-paddy-moisture-norms)) and Punjab mandi officials ([Tribune, 5 Oct 2024](https://www.tribuneindia.com/news/punjab/dont-bring-paddy-with-high-moisture-arhtiyas-warn-farmers)) agree. The rice note in the same letter (a cut between 14 and 15%) is for rice, not paddy. |

**What the engine does with it.** Moisture at or under the limit: no flag. Anything above the limit goes to a supervisor, as before. This is a policy choice of the prototype, not a rule from the notification: a formula cut inside the 12 to 14% band could in principle be applied without a supervisor. What changed is what the supervisor sees:

- **Wheat, over 12% and up to 14%:** the flag names the band, the usual cut in percent, in rupees per quintal and in rupees on this sale (for example, 13.5% moisture on 52.4 quintals: 2% of Rs 2,585 is Rs 51.70 a quintal, Rs 2,709.08 on the sale), and says it is illustrative. The rupee figure is also the flag's `impact_inr`.
- **Wheat, over 14%:** the flag says this is above the level over which grain is normally rejected and that the supervisor must decide whether to take the lot at all. No cut is quoted.
- **Paddy, over 17%:** the flag says it is above the limit. No cut or reject level is quoted because none was found.

The receipt (`reference` block in each sale snapshot, and the "Reference" line in the browser) shows the band, the cut, the date the rate was decided and, on hover, the source text.

## Known gaps

- Wheat moisture is not verified for 2026-27. The rates and the paddy moisture limit were read in official documents on 3 Dec 2026; the season start dates, any later season and any state-level relaxation still need the same check against the official letter.
- Real deductions reported in the press ("Rs 100 to 800 below MSP citing high moisture", Tribune, Karnal, Oct 2025) are many times the formula cut (at most about Rs 52 a quintal for wheat at Rs 2,585). Showing the formula cut next to the quoted rate is the point of the flag, but this table is not a claim about what any particular mandi allows.
- State-level relaxations (for example the relaxation for wheat in Punjab and Chandigarh reported for 17 April 2026, which concerned lustre loss and shrivelled and broken grains, not moisture; the notification itself was not opened) are not modelled.
- Grade A paddy, other crops (maize, mustard, bajra), and a per-sale reason code for a deduction are not modelled.

## Changing a row

Put the new rules in a JSON file and point `SAAKSHI_CONFIG` at it:

```json
{"rules": {"wheat": {"season": "RMS 2027-28", "reference_rate": "2610", "moisture_limit": "12",
  "moisture_reject": "14", "moisture_cut_bands": [["13", "1"], ["14", "2"]],
  "rate_source": "PIB release ...", "moisture_source": "FCI letter ...",
  "verified": true, "moisture_verified": true, "effective_from": "2027-04-01", "notified_on": "2026-09-30"}}}
```

A bad table (a reject level at or below the limit, bands out of order, a cut over 100%, a malformed date) is refused when the server starts, not when it is first shown.

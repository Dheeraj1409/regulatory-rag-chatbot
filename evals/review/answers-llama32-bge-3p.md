# Hand check: answers-llama32-bge, 3 passages

30 answers. Label them in `answers-llama32-bge.yaml` (same folder): `correct` (correct / partial / incorrect, against the reference answer), `sentences` (supported / partial / unsupported, each against the passages it cites only), `relevant` (true / false, each of the top 3 passages: does it state something a correct answer uses?).

## 1. act-misbranded-penalty (answerable)

**Question:** What is the penalty under section 52 for selling misbranded food?

**Reference:** A penalty of up to three lakh rupees. The Adjudicating Officer may also direct corrective action to fix the mistake, or have the food destroyed.

**Answer:**

1. The penalty for selling misbranded food under section 52 is up to three lakh rupees. *(cites 1)*
2. The penalty is not capped at a specific amount, but rather extends to three lakh rupees. *(cites 1)*
3. The penalty is for the person found guilty of an offence under section 52, and may also include a direction to take corrective action or destroy the article. *(cites 1)*
4. There is no mention of the penalty being for the manufacturer, seller, or distributor specifically. *(cites 1)*
5. The penalty is not explicitly stated to be for the first or subsequent offence. *(cites 1)*

```
<passage n="1">
Document: act-2006, page 45
Clause: 52 - Chapter IX: OFFENCES AND PENALTIES > Penalty for misbranded food
52. Penalty for misbranded food.
(1) Any person who whether by himself or by any other person on his behalf manufactures for sale or stores or sells or distributes or imports any article of food for human consumption which is misbranded, shall be liable to a penalty which may extend to three lakh rupees.
(2) The Adjudicating Officer may issue a direction to the person found guilty of an offence under this section, for taking corrective action to rectify the mistake or such article of food shall be destroyed.
</passage>
```

```
<passage n="2">
Document: act-2006, page 45
Clause: 53 - Chapter IX: OFFENCES AND PENALTIES > Penalty for misleading advertisement
53. Penalty for misleading advertisement.
(1) Any person who publishes, or is a party to the publication of an advertisement, which–
(a) falsely describes any food; or
(b) is likely to mislead as to the nature or substance or quality of any food or gives false guarantee, shall be liable to a penalty which may extend to ten lakh rupees.
(2) In any proceeding the fact that a label or advertisement relating to any article of food in respect of which the contravention is alleged to have been committed contained an accurate statement of the composition of the food shall not preclude the court from finding that the contravention was committed.
</passage>
```

```
<passage n="3">
Document: act-2006, page 4-5
Clause: 3(1)(zf) - Chapter I: PRELIMINARY > Definitions
(zf) “misbranded food” means an article of food –
(A) if it is purported, or is represented to be, or is being –
(i) offered or promoted for sale with false, misleading or deceptive claims either;
(a) upon the label of the package, or
(b) through advertisement, or
(ii) sold by a name which belongs to another article of food; or
(iii) offered or promoted for sale under the name of a fictitious individual or company as the manufacturer or producer of the article as borne on the package or containing the article or the label on such package; or
(B) if the article is sold in packages which have been sealed or prepared by or at the instance of the manufacturer or producer bearing his name and address but -
(i) the article is an imitation of, or is a substitute for, or resembles in a manner likely to deceive, another article of food under the name of which it is sold, and is not plainly and conspicuously labelled so as to indicate its true character; or
(ii) the package containing the article or the label on the package bears any statement, design or device regarding the ingredients or the substances contained therein, which is false or misleading in any material particular, or if the package is otherwise deceptive with respect to its contents; or
(iii) the article is offered for sale as the product of any place or country which is false; or
</passage>
```

## 2. act-sec31-exemption (answerable)

**Question:** Who is exempted from licensing under section 31(2) of the FSS Act?

**Reference:** A petty manufacturer who makes or sells food himself, a petty retailer, hawker, itinerant vendor or temporary stall holder, and small-scale, cottage or tiny food businesses. They must register instead, as the regulations specify.

**Answer:**

1. The persons exempted from licensing under section 31(2) of the FSS Act are not specified in the passages. *(cites 1)*

```
<passage n="1">
Document: act-2006, page 47
Clause: 63 - Chapter IX: OFFENCES AND PENALTIES > Punishment for carrying out a business without licence
63. Punishment for carrying out a business without licence. If any person or food business operator (except the persons exempted from licensing under sub-section (2) of section 31 of this Act), himself or by any person on his behalf who is required to obtain licence, manufacturers, sells, stores or distributes or imports any article of food without licence, shall be punishable with imprisonment for a term which may extend to six months and also with a fine which may extend to five lakh rupees.
</passage>
```

```
<passage n="2">
Document: licensing-compendium, page 9
Clause: 2.1.12(1) - Chapter 2: LICENSING AND REGISTRATION OF FOOD BUSINESS > Appeal
2.1.12 Appeal
(1) A Food Business Operator aggrieved by an order of the Registering Authority or Licensing Authority, as the case may be, under these Regulations may prefer an appeal to the concerned Designated Officer or the Food Safety Commissioner, as per provisions laid down under Section 31(8) and 32 (4) - (5) of the Act.
</passage>
```

```
<passage n="3">
Document: licensing-2011, page 6
Clause: 2.1.12(1) - Chapter 2: LICENSING AND REGISTRATION OF FOOD BUSINESS > Appeal
2.1.12 Appeal
(1) A Food Business Operator aggrieved by an order of the Registering Authority or Licensing Authority, as the case may be, under these Regulations may prefer an appeal to the concerned Designated Officer or the Food Safety Commissioner, as per provisions laid down under Section 31(8) and 32 (4) - (5) of the Act.
</passage>
```

## 3. claims-no-added-sugar (answerable)

**Question:** When is a "no added sugar" claim allowed?

**Reference:** Only if no sugars of any type have been added (sucrose, glucose, honey, molasses, jaggery and so on); the food contains no ingredients that contain sugars (jams, jellies, sweetened fruit, concentrated fruit juice); it contains no sugar-containing ingredients used as a substitute for added sugars; and its sugar content hasn't been raised above what the ingredients contribute (for example by enzymatic hydrolysis of starch).

**Answer:**

1. Claims regarding the non-addition of sugars to a food may be made if the following conditions are met, namely: no sugars of any type have been added to the food, the food contains no ingredients that contain sugars as an ingredient, the food contains no ingredients containing sugars that substitute for added sugars, and the sugars content of the food itself has not been increased above the amount contributed by the ingredients by some other means. *(cites 1, 2)*
2. Additionally, claims regarding the non-addition of sugars to a food may also be made where sugars are naturally present in the food, and in such case the following indication shall also appear on the label. ‘CONTAINS NATURALLY OCCURRING SUGARS’. *(cites 1, 2)*

```
<passage n="1">
Document: claims-compendium, page 4
Clause: 6 - Non-addition claims
6. Non-addition claims.-
(1) Non-addition of sugars.- (a) Claims regarding the non-addition of sugars to a food may be made if the following conditions are met, namely:-
(i) no sugars of any type have been added to the food (Examples: sucrose, glucose, honey, molasses, corn syrup, etc.);
(ii) the food contains no ingredients that contain sugars as an ingredient (Examples: jams, jellies, sweetened chocolate, sweetened fruit pieces, etc.);
(iii) the food contains no ingredients containing sugars that substitute for added sugars (Examples: non-reconstituted concentrated fruit juice, dried fruit paste, etc.); and
(iv) the sugars content of the food itself has not been increased above the amount contributed by the ingredients by some other means (Example: the use of enzymes to hydrolyse starches to release sugars). (b) Claims regarding the non-addition of sugars to a food may also be made, where sugars are naturally present in the food, and in such case the following indication shall also appear on the label. ‘CONTAINS NATURALLY OCCURRING SUGARS’.
3[(2) Non-addition of sodium salts. - Claims regarding the non-addition of sodium salts to a food, including “no added salt”, may be made, if the following conditions are met, namely:
(a) the food contains no added sodium salts, including but not limited to sodium chloride and sodium tripolyphosphate;
(b) the food contains no ingredients that contain added sodium salts including but not limited to sauces, pickles, pepperoni, soya sauce, salted fish and fish sauce; and
(c) the food contains no ingredients that contain sodium salts that are used to substitute for added salt, including but not limited to seaweed.]
</passage>
```

```
<passage n="2">
Document: claims-2018, page 23
Clause: 6 - Non-addition claims
6. Non-addition claims.-
(1) Non-addition of sugars.- (a) Claims regarding the non-addition of sugars to a food may be made if the following conditions are met, namely:-
(i) no sugars of any type have been added to the food (Examples: sucrose, glucose, honey, molasses, corn syrup, etc.);
(ii) the food contains no ingredients that contain sugars as an ingredient (Examples: jams, jellies, sweetened chocolate, sweetened fruit pieces, etc.);
(iii) the food contains no ingredients containing sugars that substitute for added sugars (Examples: non-reconstituted concentrated fruit juice, dried fruit paste, etc.); and
(iv) the sugars content of the food itself has not been increased above the amount contributed by the ingredients by some other means (Example: the use of enzymes to hydrolyse starches to release sugars). (b) Claims regarding the non-addition of sugars to a food may also be made, where sugars are naturally present in the food, and in such case the following indication shall also appear on the label. ‘CONTAINS NATURALLY OCCURRING SUGARS’.
(2) Non-addition of salt (Sodium chloride).- Claims regarding the non-addition of salt (sodium chloride) to a food, including “no added salt”, may be made if the following conditions are met, namely:-
(a) The food contains no added salt (sodium chloride); and
(b) The food contains no ingredients that contain added salt (sodium chloride) including but not limited to sauces, pickles, pepperoni, soya sauce, salted fish, fish sauce.
</passage>
```

```
<passage n="3">
Document: claims-2018, page 24
Clause: 6 - Non-addition claims
(3) Non-Addition of additives.- Claims regarding the non-addition of additives including functional classes of additives as specified in Food Safety and Standards (Food Product Standards and Food Additives) Regulations, 2011 to a food, may be made if that the additive for which claim is made-
(a) has not been added to the food;
(b) is not contained in any ingredient of the food;
(c) is one which is allowed to be added in particular products as specified in Food Safety and Standards (Food Product Standards and Food Additives) Regulations, 2011; and
(d) has not been substituted by another additive giving the food equivalent characteristics
(4) Additional conditions for non-addition claims.- The additional conditions or disclaimer statements may be used with non-addition claims to assist consumer understanding of the claims provided that the disclaimer statements shall be conspicuous and legible.
</passage>
```

## 4. claims-probiotic (answerable)

**Question:** What count of live bacteria does a product need to claim it is a source of probiotics?

**Reference:** At least 10^8 colony forming units (CFU) in the recommended serving size per day.

**Answer:**

1. Product contains ≥10^8 Colony Forming Unit in the recommended serving size per day *(cites 2, 3)*
2. The product must contain live microorganisms that are capable of surviving the stomach and colon, and must be present in sufficient numbers to exert a beneficial effect on health *(cites 3)*
3. The product must be a source of live microorganisms that are beneficial to health *(cites 3)*

```
<passage n="1">
Document: fpsfa-comp-app-b, page 63-64
Clause: Appendix B, 2(4) - Appendix B: Microbiological Requirements:
| S. No. | Product description | Aerobic Plate Count |  |  |  | Yeast and Mold Count |  |  |  | Enterobacteriaceae count |  |  |  |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S. No. | Product description | Sampling plan |  | Limit (cfu/g or ml) |  | Samplin g plan |  | Limit (cfu/g or ml) |  | Samplin g plan |  | Limit (cfu/g or ml) |  |
| S. No. | Product description | n | c | m | M | n | c | m | M | n | c | m | M |
| 1. | Health Supplements, Nutraceuticals, Food for Special Dietary Use, Food for Special Medical Purpose and Novel Food for consumption after processing | 5 | 3 | 1x10^6 | 1x10^7 | 5 | 3 | 1x10^4 | 1x10^5 | 5 | 3 | 1x10^3 | 1x10^4 |
| 2. | Health Supplements, Nutraceuticals, Food for Special Dietary Use, Food for Special Medical Purpose and Novel Food for direct consumption | 5 | 2 | 1x10^4 | 1x10^5 | 5 | 2 | 1x10^2 | 1x10^3 | 5 | 2 | 1x10^2 | 1x10^3 |
| 3. | Probiotics and products containing specified live microorganisms* | NA |  |  |  | NA |  |  |  | NA |  |  |  |
|  | Test Methods | IS 5402/ISO 4833 |  |  |  | IS 5403/ ISO 21527 Part 1 and Part 2 |  |  |  | ISO 21528 Part 2 |  |  |  |
Note:- *Should contain only the specified microorganism(s) at the level claimed on the label. The counts have to be determined using methodology appropriate for the organisms. e.g. For Lactic acid bacteria ISO 15214/IS 16068, for Bifidobacteria ISO 29981
Table 10B: Microbiological Standards for Health Supplements, Nutraceuticals, Food for Special Dietary Use, Food for Special Medical Purpose, Functional Food and Novel Food – Food Safety Criteria
</passage>
```

```
<passage n="2">
Document: claims-compendium, page 9
Clause: Schedule I - Schedule I
| Sl. | Nutrient or | Claim | Conditions |
|---|---|---|---|
| 12. | Vitamin(s) or Mineral(s) | High | The food provides at least - 30 per cent. of Recommended Dietary Allowance per 100 g for solids; or 15 per cent. of Recommended Dietary Allowance per 100 ml for liquids; or 10 per cent. of Recommended Dietary Allowance per 100 kcal; or 30 per cent. of Recommended Dietary Allowance per serving |
| 13. | Sodium | Low | Product contains not more than 0.12 g of sodium per 100 g for solids or 100 ml for liquids. |
| 13. | Sodium | Very low | Product contains not more than 0.04 g of sodium per 100 g for solids or 100 ml for liquids. |
| 13. | Sodium | Sodium free | Product contains not more than 0.005 g of sodium per 100 g for solids or 100 ml for liquids. |
| 14. | Dietary fibre | Source | Product contains at least - 3 g of fibre per 100 g for solids; or 1.5 g of fibre per 100 ml for liquids; or 1.5 g of fibre per 100 kcal. |
| 14. | Dietary fibre | High or Rich | The product contains at least - 6 g of fibre per 100 g for solids; or 3 g of fibre per 100 ml for liquids; or 3 g of fibre per 100 kcal. |
| 15. | Probiotics | Source | Product contains ≥10^8 Colony Forming Unit in the recommended serving size per day |
| 16. | Glycemic index (GI)* | Low GI | GI value below 55 A food’s GI indicates the rate at which the carbohydrate in the food is broken down into glucose and absorbed from the gut into the blood |
| 17. | Docosahexaenoic acid (DHA) | Source | Product contains at least 40 mg of DHA per 100 g or per 100 kcal. |
| 18. | Lactose | Free | Lactose content in the product shall not exceed 0.1 per cent. |
</passage>
```

```
<passage n="3">
Document: claims-amd-3, page 13
Clause: 6
| 13. | Sodium | Low | Product contains not more than 0.12 g of sodium per 100 g for solids or 100 ml for liquids. |
|---|---|---|---|
| 13. | Sodium | Very low | Product contains not more than 0.04 g of sodium per 100 g for solids or 100 ml for liquids. |
| 13. | Sodium | Sodium free | Product contains not more than 0.005 g of sodium per 100 g for solids or 100 ml for liquids. |
| 14. | Dietary fibre | Source | Product contains at least - 3 g of fibre per 100 g for solids; or 1.5 g of fibre per 100 ml for liquids; or 1.5 g of fibre per 100 kcal. |
| 14. | Dietary fibre | High or Rich | The product contains at least - 6 g of fibre per 100 g for solids; or 3 g of fibre per 100 ml for liquids; or 3 g of fibre per 100 kcal. |
| 15. | Probiotics | Source | Product contains ≥10^8 Colony Forming Unit in the recommended serving size per day |
| 16. | Glycemic index (GI)* | Low GI | GI value below 55 A food’s GI indicates the rate at which the carbohydrate in the food is broken down into glucose and absorbed from the gut into the blood |
| 17. | Docosahexaenoic acid (DHA) | Source | Product contains at least 40 mg of DHA per 100 g or per 100 kcal. |
| 18. | Lactose | Free | Lactose content in the product shall not exceed 0.1 per cent. |
| 19. | Gluten | Free | Gluten content in the product shall not exceed 20 mg/kg. |
</passage>
```

## 5. cont-pulse-flours (answerable)

**Question:** Do the lead and cadmium limits for pulses also apply to pulse flours like besan or sattu?

**Reference:** From 1 December 2026, yes: the amendment notified on 14 May 2026 changes the Lead entry from "Pulses" to "Pulses and Pulse flours", and the Cadmium entry to "Pulses and Pulse flours, excluding soybean dry". As of November 2026 it is notified but not yet in force.

**Answer:**

1. The lead and cadmium limits for pulses also apply to pulse flours like besan or sattu. *(cites 1)*
2. The limits for cadmium are specified for pulses and pulse flours, excluding soybean dry. *(cites 1)*
3. The limits for lead are specified for pulses and pulse flours, excluding soybean dry. *(cites 1)*
4. The limits for cadmium and lead are specified in the Table in the Food Safety and Standards (Contaminants, toxins and Residues) Regulations, 2011. *(cites 1)*

```
<passage n="1">
Document: contaminants-amd-17, page 4-5
Clause: 2
2. In the Food Safety and Standards (Contaminants, toxins and Residues) Regulations, 2011 (hereinafter referred to as the said regulations), in regulation 2.1 relating to “METAL CONTAMINANTS”, in sub- regulation 2.1.1, in clause 2,-
(a) in the Table,
(i) against serial number 1 relating to ‘Lead’, in column (2), for the word “Pulses”, the words “Pulses and Pulse flours” shall be substituted;
(ii) against serial number 3 relating to ‘Arsenic’, in column (2), for the words and brackets “Edible fats and oils (edible fats and oils not covered by individual standards)”, the words, brackets and symbol “Edible fats and oils (edible fats and oils not covered by individual standards)* ” shall be substituted;
(iii) against serial number 5 relating to ‘Cadmium’, in column (2), for the words “Pulses, excluding soybean dry”, the words “Pulses and Pulse flours, excluding soybean dry” shall be substituted;
(b) after the Table, the following shall be inserted, namely:- “*Note.- For fish oils, the Maximum level (ML) of inorganic arsenic (As-in) that is 0.1 mg/kg will be applicable. While testing, if the total arsenic concentration is below the ML for inorganic arsenic, no further testing is required, and the sample is determined to be compliant with the ML. If the total arsenic concentration is above the ML for inorganic arsenic, follow-up testing shall be done to determine if the inorganic arsenic concentration is above the ML.”.
</passage>
```

```
<passage n="2">
Document: fpsfa-comp-app-a, page 37
Clause: Appendix A, 6.2.1 - Appendix A: I.FOOD CATEGORY SYSTEM > II. FOOD CATEGORY DESCRIPTIONS > Flours and starches (including soybean powder) > Flour
6.2.1 Flour Flour is produced from the milling of grain, cereals and tubers (e.g. cassava) and seeds, pith or soft core of palm tree. Includes flour pastes for bread and flour confectionery, flour for bread, pastries, noodles and pasta, and flour mixes (physical mixtures of flours from different cereal or grain sources, which are different from mixes for bakery goods (dry mixes containing flour and other ingredients, categories 7.1.6 (mixes for ordinary bakery wares) and 7.2.3 (mixes for fine bakery wares) such as Atta, besan, suji, durum wheat flour, self-rising flour, enriched flour, instantized flour, corn flour, corn meal, kuttu-ka-atta, singhade-ka-atta, roasted soybean flour, konjac flour, and maida (refined wheat flour) and sago flour.
</passage>
```

```
<passage n="3">
Document: fpsfa-comp-ch2-4, page 78-79
Clause: 2.4.33 - Chapter 2: FOOD PRODUCT STANDARDS > CEREALS AND CEREAL PRODUCTS
2.4.33. Roasted Bengal Gram Flour (Chana Sattu)- (1) Sattu shall be obtained from clean, washed, dried and sound grains of gram (Cicer arietinum) after grinding of roasted form. (2) It shall be of uniform color, having characteristic taste, smell and flavour associated with the product and shall be free from insect infestation, live and dead insects, insect fragments, mould or mites, and larvae; free from rodent hair and excreta; fermented and musty odour, or any objectionable odour. (3) It shall also be free from extraneous matter or any other adulterant and fungal contamination. (4) It shall conform to the following standards, namely:-
| S.No. | Requirements | Limits |
|---|---|---|
| (i) | Moisture, per cent. by mass, not more than | 8.0 |
| (ii) | Acid insoluble ash (dry basis), per cent. by mass, not more than | 0.5 |
| (iii) | Alcoholic acidity, per cent. by mass, not more than | 0.15 |
| (iv) | Crude fibre (on dry basis), per cent. by mass, not more than | 3.0 |
| (v) | Crude protein (Nx6.25), per cent. by mass(on dry basis), not less than | 20.0 |
| (vi) | Particle size* | 100 per cent. pass through 35 mesh sieve. |
| (vii) | Uric acid (mg per kg), not more than | 100 |
* Note: - The parameter “Particle size” shall not be applicable for intermediate products which are not meant for direct consumption.
</passage>
```

## 6. faq-lab-iodised-salt (answerable)

**Question:** Does iodised salt need to carry the +F fortified logo?

**Reference:** No. Iodisation of common salt has been mandatory since 2005, so iodised salt (fortified with iodine only) doesn't need the +F logo. Other fortified foods must carry it.

**Answer:**

1. No, the requirement of carrying “+F *(cites 1, 3)*
2. Iodized Salt (fortified with Iodine only) shall not be applicable. *(cites 1)*
3. The +F logo is required for Double Fortified Salt. *(cites 2)*
4. The +F logo is required for fortified foods that carry a tagline “SampoornaPoshanSwasthJeevan”. *(cites 3)*

```
<passage n="1">
Document: faq-labelling, page 6
Clause: 38
38. Is ‘+F’ logo required for both Iodized Salt (fortified with Iodine only) and Double Fortified Salt? Since the Iodization of common salt is mandatory since 2005, the product does not require any promotion as a fortified commodity. Hence the requirement of carrying “+F" logo on label in case of Iodized Salt (fortified with Iodine only) shall not be applicable.
</passage>
```

```
<passage n="2">
Document: fortification-compendium, page 3-4
Clause: 7 - Part 3: GENERAL OBLIGATIONS > Packaging and Labeling Requirements
7. Packaging and Labeling Requirements. – (1) All fortified food shall be packaged in a manner that takes into consideration the nature of the fortificant added and its effect on the shelf life of such food.
(2) Every package of fortified food shall carry the words “fortified with ………… (name of the fortificant)” and the logo, specified in Schedule-II of these regulation, on its label. It may also carry a tag line “Sampoorna Poshan Swasth Jeevan” under the logo.
1[Provided that the requirements as specified in sub-regulation (2) is not required in case of iodized salt (when fortified with iodine).]
(3) provisions of the Food Safety and Standards (Packaging and Labeling) Regulations, 2011, shall also apply to the fortified foods.
2[(4) Every package of food, fortified with Iron shall carry a statement “People with Thalassemia may take under medical supervision and persons with Sickle Cell Anaemia are advised not to consume iron fortified food products.”]
(5) All manufacturers and packers of fortified food complying with the provisions of the Act and rules or regulations made thereunder on fortified food shall be permitted to make a nutrition claim in relation to an article of fortified food under the Food Safety and Standards (Packaging and Labeling) Regulations, 2011.
</passage>
```

```
<passage n="3">
Document: faq-labelling, page 6
Clause: 40
40. What are the specifications for +F logo to be mentioned on these foods? As per Schedule-I, of FSS (Labelling and Display) Regulations, 2020, every package of fortified food shall carry the words “fortified with …………(name of the fortificant)” and the +F logo, on the label. It may also carry a tagline “SampoornaPoshanSwasthJeevan” under the logo. example:
</passage>
```

## 7. fort-label (answerable)

**Question:** What must the label of a fortified food say?

**Reference:** "Fortified with" followed by the name of the fortificant, and the +F logo; it may also carry the tagline "Sampoorna Poshan Swasth Jeevan" under the logo. Iodised salt fortified only with iodine doesn't need this.

**Answer:**

1. Every package of fortified food shall carry the words “fortified with …………(name of the fortificant)” and the +F logo, on the label. *(cites 1, 2, 3)*
2. It may also carry a tagline “SampoornaPoshanSwasthJeevan” under the logo. *(cites 1, 2, 3)*
3. The logo must be specified as per Schedule-I of the Food Safety and Standards (Labelling and Display) Regulations, 2020. *(cites 3)*
4. The label must also carry the words “fortified with …………(name of the fortificant)” as specified in Schedule-I of the Food Safety and Standards (Labelling and Display) Regulations, 2020. *(cites 3)*

```
<passage n="1">
Document: faq-labelling, page 6
Clause: 40
40. What are the specifications for +F logo to be mentioned on these foods? As per Schedule-I, of FSS (Labelling and Display) Regulations, 2020, every package of fortified food shall carry the words “fortified with …………(name of the fortificant)” and the +F logo, on the label. It may also carry a tagline “SampoornaPoshanSwasthJeevan” under the logo. example:
</passage>
```

```
<passage n="2">
Document: fortification-2018, page 9-10
Clause: 7 - Part 3: GENERAL OBLIGATIONS > Packaging and Labeling Requirements
7. Packaging and Labeling Requirements. – (1) All fortified food shall be packaged in a manner that takes into consideration the nature of the fortificant added and its effect on the shelf life of such food.
(2) Every package of fortified food shall carry the words “fortified with ………… (name of the fortificant)” and the logo, specified in Schedule-II of these regulation, on its label. It may also carry a tag line “Sampoorna Poshan Swasth Jeevan” under the logo.
(3) provisions of the Food Safety and Standards (Packaging and Labeling) Regulations, 2011, shall also apply to the fortified foods.
(4) Every package of food, fortified with Iron shall carry a statement “People with Thalassemia may take under medical supervision”.
(5) All manufacturers and packers of fortified food complying with the provisions of the Act and rules or regulations made thereunder on fortified food shall be permitted to make a nutrition claim in relation to an article of fortified food under the Food Safety and Standards (Packaging and Labeling) Regulations, 2011.
</passage>
```

```
<passage n="3">
Document: labelling-2020, page 41-42
Clause: Schedule I - Schedule I
Schedule-I
(See regulation 5 (7) (e))
(1) Every package of fortified food shall carry the words “fortified with ………… (name of the fortificant)” and the logo, as specified below, on the label. It may also carry a tag line “Sampoorna Poshan Swasth Jeevan” under the logo. Fortified with…. SAMPOORNA POSHAN ….   SWASTHA JEEVAN
(2) Every package of certified organic food as per Food Safety and Standards (Organic Foods) Regulations, 2017 shall carry the logo as specified below:
</passage>
```

## 8. fpsfa-batter-microbiology (answerable)

**Question:** What Staphylococcus aureus limits apply to ready-to-cook batters and doughs?

**Reference:** Under the process hygiene criteria for food grain products (Appendix B, Table 9A): n = 5, c = 2, m = 10^2 cfu/g and M = 10^3 cfu/g, and the same values for Enterobacteriaceae.

**Answer:**

1. The limit for Staphylococcus aureus in ready-to-cook batters and doughs is 10^3 cfu/g *(cites 2, 3)*
2. The acceptable limit for Staphylococcus aureus in ready-to-cook batters and doughs is 10^2 cfu/g *(cites 2, 3)*
3. The acceptable limit for Staphylococcus aureus in ready-to-cook batters and doughs is 5 cfu/g *(cites 2, 3)*
4. The acceptable limit for Staphylococcus aureus in ready-to-cook batters and doughs is 2 cfu/g *(cites 2, 3)*

```
<passage n="1">
Document: fpsfa-comp-app-b, page 57-59
Clause: Appendix B, 2(4) - Appendix B: Microbiological Requirements:
4. Listeria monocytogenes Microbiology of the food chain -- Horizontal method for the detection and enumeration of Listeria monocytogenes and of Listeria spp. -- Part 1: Detection method –ISO 11290-1 Microbiology of the food chain -- Horizontal method for the detection and enumeration of Listeria monocytogenes and of Listeria spp. -- Part 2: enumeration method –ISO 11290-2 Microbiology of Food and Feeding Stuffs - Horizontal method for Detection and Enumeration of Listeria Monocytogenes, Part 1: Detection Method -IS 14988-1 Microbiology of Food and Animal Feeding Stuffs - Horizontal Method for the Detection and Enumeration of Listeria monocytogenes, Part 2: Enumeration Method- IS 14988-2]
77[Table-9 Microbiological Standards of Food Grain Products Table 9A: Microbiological Standards of Food Grain Products – Process Hygiene Criteria
| Sr. No. | Product Description | Staphylococcus aureus count (cfu/g) |  |  |  |  | Enterobacteriaceae count(cfu/g) |  |  |  |
|---|---|---|---|---|---|---|---|---|---|---|
| Sr. No. | Product Description | Sampling plan |  |  | Limit |  | Sampling plan |  | Limit |  |
| Sr. No. | Product Description | n | c |  | m | M | n | c | m | M |
| 1. | Sprouted grains, sweet corn cob or packed wet grains for direct consumption | NA |  |  |  |  | 5 | 2 | 10 | 10^2 |
| 2. | Batters and doughs (Ready to Cook) | 5 | 2 | 10^2 |  | 10^3 | 5 | 2 | 10^2 | 10^3 |
| 3. | Fermented products other than batters and doughs (ready to cook) including bread, cakes and doughnuts, other ready to eat grain products, malted milk food, instant noodles, and pasta products | NA |  |  |  |  | 5 | 2 | 10 | 10^2 |
|  | Test Methods | IS:5887, Part 2 and IS 5887 part 8(Sec 1)/ ISO 6888-1 or IS:5887Part 8 (Sec2)/ISO 6888-2 |  |  |  |  | IS/ISO 7402/ ISO 21528 Part 2 |  |  |  |
Table 9B: Microbiological Standards of Food Grain Products – Food Safety Criteria
</passage>
```

```
<passage n="2">
Document: fpsfa-comp-app-b, page 59
Clause: Appendix B, 2(4) - Appendix B: Microbiological Requirements:
| Sr. No. | Product Description | Salmonella |  |  | Listeria monocytogenes |  |  |
|---|---|---|---|---|---|---|---|
| Sr. No. | Product Description | Sampling plan |  | Limit | Sampling plan |  | Limit |
| Sr. No. | Product Description | n | c | m | n | c | m |
| 1. | Sprouted grains, sweet corn cob or packed wet grains for direct consumption | 5 | 0 | Absent/25 g | 5 | 0 | Absent/25 g |
| 2. | Batters and Doughs (Ready to Cook) | NA |  |  | NA |  |  |
| 3. | Fermented products other than batters and doughs (ready to cook) including bread, cakes, doughnuts, other ready to eat grain products, malted milk food, instant noodles* and pasta products* | 5 | 0 | Absent/25 g | 5 | 0 | Absent/25 g |
|  | Test Methods | IS: 5887 Part3 / ISO:6579 |  |  | IS: 14988, Part 1 / ISO 11290-1 |  |  |
</passage>
```

```
<passage n="3">
Document: fpsfa-2011, page 217-218
Clause: Appendix B, 3 - Appendix B: Microbiological Requirements:
| Sl No Products | Parameters | Limits |
|---|---|---|
| 9 Pickles | Mould count | Absent in 25 gm / ml |
| 10 Fruits Cereal Flakes | Mould count | Absent in 25 gm / ml |
| 11 Candied and Crystalised or Glazed Fruit and Peel | Mould count | Absent in 25 gm / ml |
| 12 a) All Fruits and Vegetable products and ready - | a. Flat Sour Organisms | (i) Not more than 10,000 cfu / gm for |
| to - serve Beverages including Fruit Beverages |  | those products which have pH less than 5.2 |
| and Synthetic products covered under |  | (ii) Nil for those products which have |
| Regulation 2.3 |  | pH more than 5.2 |
| b) Table olives | b. Staphylococcus aureus | Absent in 25 gm / ml |
| c) Raisins | c. Salmonella | Absent in 25 gm / ml |
| d) Pistachio nuts | d. Shigella | Absent in 25 gm / ml |
| e) Dates | e. Clostridium botulinum | Absent in 25 gm / ml |
| f) Dry fruits and nuts | f. E. Coli | Absent in 1 gm / ml |
| g) Vinegars | g. Vibrio Cholera | Absent in 25 gm/ ml |
International Numbering System (INS) for Food Additives- The following list is only for identifying the food additive and their synonyms as published by the Codex on 23.11.2005 Codex. For the latest updates, JECFA/Codex website may be referred to (www.codexalimentarius.net, www.codexalimentarius.net/web/jecfa.jsp) A. List sorted by INS number
| Sl. | INS | Food Additive Name | Technical functions |
|---|---|---|---|
| No.Number |  |  |  |
| 1 | 2 | 3 | 4 |
| 1. | 100 | Curcumins | Colour |
| 2. | 100(i) | Curcumin | Colour |
| 3. | 100(ii) | Turmeric | Colour |
| 4. | 101 | Riboflavins | Colour |
| 5. | 101(i) | Riboflavin | Colour |
| 6. | 101(ii) | Riboflavin 5'-phosphate, sodium | Colour |
| 7. | 102 | Tartrazine | Colour |
| 8. | 103 | Alkanet | Colour |
| 9. | 104 | Quinoline yellow | Colour |
| 10. | 107 | Yellow 2G | Colour |
| 11. | 110 | Sunset yellow FCF | Colour |
| 12. | 120 | Carmines | Colour |
| 13. | 121 | Citrus red 2 | Colour |
| 14. | 122 | Azorubine / Carmoisine | Colour |
| 15. | 123 | Amaranth | Colour |
| 16. | 124 | Ponceau 4R | Colour |
| 17. | 125 | Ponceau SX | Colour |
| 18. | 127 | Erythrosine | Colour |
</passage>
```

## 9. fu-gluten-free (followup)

**Question:** Is there a similar limit for calling something gluten free?
**Meant:** What is the maximum gluten content allowed for a product labelled gluten free?
**Searched as:** Is there a similar limit for calling something gluten-free?

**Reference:** The gluten content must not exceed 20 mg/kg.

**Answer:**

1. Yes, there is a limit for calling something gluten-free. The limit is 20 mg/kg. *(cites 3)*

```
<passage n="1">
Document: labelling-amd-2, page 4
Clause: 2
2. In the Food Safety and Standards (Labelling and Display) Regulations, 2020 (herein after refer as said regulations), -
(1) in regulation 5, -
(i) in sub-regulation (3), -
(a) in clause (b)(ii)(C), -
(A) for second proviso, the following proviso shall be substituted, namely: - “Provided that saturated fat and trans fat to be given only if total fat content is more than 0.5% in final food.”
(B) after the second proviso, the following proviso shall be inserted, namely: - “Provided further that cholesterol content to be given only for products containing fats of animal origin and where total fat content is more than 0.5%.”
(b) for clause (c)(xi), the following shall be substituted, namely, - “(xi) Chewing gum and bubble gum”;
(ii) in sub-regulation (7), in clause (e), for the word and figures „Schedule II‟, „Schedule I‟ shall be substituted;
(iii) in sub-regulation (10), after clause (b)(i) the following proviso shall be inserted, namely, - “Provided that for products with shelf life of more than three months, the “DD/MM/YY” format may also be used.”
(iv) in sub-regulation (14), -
(a) in clause (i), after the words “(To be declared as name of the cereal)”; the following shall be inserted, namely, - “except (a) wheat based glucose syrups including dextrose*; (b) wheat based maltodextrins*; (c) glucose syrups based on barley; (d) cereals used for making alcoholic distillates including ethyl alcohol of agricultural origin; Note: * The products thereof, provided these ingredients have been assessed as safe and gluten shall not be more than 20 mg/kg.”
(b) For the second proviso, the following proviso shall be substituted, namely: - “Provided further that this declaration is not required in case of oils and distilled alcoholic beverages derived from these ingredients and where the product itself is a food allergen.”
</passage>
```

```
<passage n="2">
Document: labelling-compendium, page 37
Clause: Schedule II, 2.5(1) - Schedule II > Specific requirements/ restrictions on manner of labelling > Labelling of ‘Gluten Free’ products
2.5 Labelling of ‘Gluten Free’ products
(1) The term "Gluten Free" shall be printed in the immediate proximity of the name of the product in the case of products described in regulation 2.14 of the Food Safety and Standards (Food Products Standards and Food Additives) Regulations, 2011, namely:- “Gluten Free” In case any gluten free product is manufactured in a plant where gluten containing products are also manufactured this shall be declared on the label as “Processed in a plant where gluten containing products are manufactured”.
</passage>
```

```
<passage n="3">
Document: claims-amd-3, page 13
Clause: 6
| 13. | Sodium | Low | Product contains not more than 0.12 g of sodium per 100 g for solids or 100 ml for liquids. |
|---|---|---|---|
| 13. | Sodium | Very low | Product contains not more than 0.04 g of sodium per 100 g for solids or 100 ml for liquids. |
| 13. | Sodium | Sodium free | Product contains not more than 0.005 g of sodium per 100 g for solids or 100 ml for liquids. |
| 14. | Dietary fibre | Source | Product contains at least - 3 g of fibre per 100 g for solids; or 1.5 g of fibre per 100 ml for liquids; or 1.5 g of fibre per 100 kcal. |
| 14. | Dietary fibre | High or Rich | The product contains at least - 6 g of fibre per 100 g for solids; or 3 g of fibre per 100 ml for liquids; or 3 g of fibre per 100 kcal. |
| 15. | Probiotics | Source | Product contains ≥10^8 Colony Forming Unit in the recommended serving size per day |
| 16. | Glycemic index (GI)* | Low GI | GI value below 55 A food’s GI indicates the rate at which the carbohydrate in the food is broken down into glucose and absorbed from the gut into the blood |
| 17. | Docosahexaenoic acid (DHA) | Source | Product contains at least 40 mg of DHA per 100 g or per 100 kcal. |
| 18. | Lactose | Free | Lactose content in the product shall not exceed 0.1 per cent. |
| 19. | Gluten | Free | Gluten content in the product shall not exceed 20 mg/kg. |
</passage>
```

## 10. fu-sattu-food-category (followup)

**Question:** Which food category of the additives appendix is it under?
**Meant:** Which food category of the additives appendix does sattu fall under?
**Searched as:** Which food category of the additives appendix is chana sattu under?

**Reference:** Category 6.6, Batters: products of flaked or ground cereal or grain, including dry mixes of the cereal or grain component; its examples include idli, vada or dosa mixes, pongal mix and sattu. The additives permitted for that category in Appendix A apply.

**Answer:**

1. Chana sattu is under food category 6.6 Batters. *(cites 2)*
2. This food category includes products sold as dry mix of cereal or grain component. *(cites 2)*
3. Examples include idli or vada or dosa batters, upma, idli or vada or dosa mixes, pongal mix, sattu, etc. *(cites 2)*

```
<passage n="1">
Document: fpsfa-comp-ch2-4, page 78-79
Clause: 2.4.33 - Chapter 2: FOOD PRODUCT STANDARDS > CEREALS AND CEREAL PRODUCTS
2.4.33. Roasted Bengal Gram Flour (Chana Sattu)- (1) Sattu shall be obtained from clean, washed, dried and sound grains of gram (Cicer arietinum) after grinding of roasted form. (2) It shall be of uniform color, having characteristic taste, smell and flavour associated with the product and shall be free from insect infestation, live and dead insects, insect fragments, mould or mites, and larvae; free from rodent hair and excreta; fermented and musty odour, or any objectionable odour. (3) It shall also be free from extraneous matter or any other adulterant and fungal contamination. (4) It shall conform to the following standards, namely:-
| S.No. | Requirements | Limits |
|---|---|---|
| (i) | Moisture, per cent. by mass, not more than | 8.0 |
| (ii) | Acid insoluble ash (dry basis), per cent. by mass, not more than | 0.5 |
| (iii) | Alcoholic acidity, per cent. by mass, not more than | 0.15 |
| (iv) | Crude fibre (on dry basis), per cent. by mass, not more than | 3.0 |
| (v) | Crude protein (Nx6.25), per cent. by mass(on dry basis), not less than | 20.0 |
| (vi) | Particle size* | 100 per cent. pass through 35 mesh sieve. |
| (vii) | Uric acid (mg per kg), not more than | 100 |
* Note: - The parameter “Particle size” shall not be applicable for intermediate products which are not meant for direct consumption.
</passage>
```

```
<passage n="2">
Document: fpsfa-comp-app-a, page 39
Clause: Appendix A, 6.6 - Appendix A: I.FOOD CATEGORY SYSTEM > II. FOOD CATEGORY DESCRIPTIONS > Batters
6.6 Batters Products containing flaked or ground cereal or grain that when combined with other ingredients (e.g. water, milk, egg, fats, milk solids, spices, seasonings etc.) may be used as a coating for fish or poultry and includes products sold as dry mix of cereal or grain component. Examples include idli or vada or dosa batters, upma, idli or vada or dosa mixes, pongal mix, sattu, etc., batters for breading or batters for fish or poultry etc. Doughs (e.g. for bread) are found in 7.1.4, and other mixes (e.g. for bread or cakes) are found in 7.1.6 and 7.2.3, respectively.
</passage>
```

```
<passage n="3">
Document: fpsfa-amd-83, page 35-36
Clause: 2(10)(b)
(11) in Chapter 3, (I) in APPENDIX A,- (a) under the heading “I. FOOD CATEGORY SYSTEM”, in the food category ‘4.2.1.3’, for the words “processed vegetables”, the words “processed and packaged vegetables” shall be substituted; (b) under the heading “ II. FOOD CATEGORY DESCRIPTIONS”,- (i) for the description of food category ‘4.2.1.3’, the following shall be substituted, namely:- “4.2.1.3 Peeled, cut or shredded, minimally processed and packaged vegetables [(including mushrooms and fungi, roots and tubers, fresh pulses and legumes, and aloe vera) sea weeds, nuts and seeds] Fresh vegetables, e.g. peeled raw potatoes that are presented to the consumer to be cooked at home (for example, in the preparation of hash brown potatoes). Fresh vegetables which are minimally processed and are packaged.”; (ii) for Food Category 14.1.2 relating to ‘Fruit and vegetable juices’, for the brackets and figures “(14.1.2.3)”, the brackets and figures “(14.1.2.2)” shall be substituted; (c) under the heading “IV.USE OF FOOD ADDITIVES IN FOOD PRODUCTS”, in Table 4 relating to ‘Fruits and vegetables’, against Food Category System 4.2.1.3, in the corresponding entry under Food category name, for the words “processed vegetables”, the words “processed and packaged vegetables” shall be substituted; (d) under the heading “Notes to the Food Additives mentioned in the Table 1 to 15”, against the Note No. ‘408’,
for the entry, the following entry shall be substituted, namely:- “Only for bakery shortening and interesterified vegetable fats to be used in bakery applications”.; (e) under the heading ‘ANNEX TO GMP Table’, in Serial number 26, against category number 4.2.1.3, in the corresponding entry under Food Category, for the words “processed vegetables”, the words “processed and packaged vegetables” shall be substituted [ADVT.-III/4/Exty./600/2024-25] (II) in APPENDIX B, - (a) for Table 6, the following shall be substituted, namely:- “Table 6A: Microbiological Standards for Baker’s Yeast- Process Hygiene Criteria
</passage>
```

## 11. hi-claims-high-protein (hinglish)

**Question:** Kya main apne sattu pack pe 'high protein' likh sakta hoon? Uske liye kya chahiye?
**Meant:** Can I write "high protein" on my sattu pack? What is needed for it?
**Searched as:** Can I label a sattu pack as 'high protein'? What does it need to be?

**Reference:** Yes, if the product meets the Schedule I condition for a "rich" or "high" protein claim: at least 20% of the Recommended Dietary Allowance per 100 g for solids (or 20% of the RDA per serving, or 10% per 100 kcal). A "source of protein" claim needs half that (10% of the RDA per 100 g). The protein content must also be declared in the nutrition information on the label, in grams.

**Answer:**

1. Yes, a sattu pack can be labeled as 'high protein' if it contains not less than 20.0% of crude protein (Nx6.25) by mass on dry basis. *(cites 1, 2)*
2. The protein content should be calculated on a dry basis and should not be less than 20.0%. *(cites 1, 2)*
3. The protein content should be calculated using the formula Nx6.25, where N is the nitrogen content. *(cites 1, 2)*
4. The protein content should be expressed as a percentage by mass on dry basis. *(cites 1, 2)*

```
<passage n="1">
Document: fpsfa-comp-ch2-4, page 78-79
Clause: 2.4.33 - Chapter 2: FOOD PRODUCT STANDARDS > CEREALS AND CEREAL PRODUCTS
2.4.33. Roasted Bengal Gram Flour (Chana Sattu)- (1) Sattu shall be obtained from clean, washed, dried and sound grains of gram (Cicer arietinum) after grinding of roasted form. (2) It shall be of uniform color, having characteristic taste, smell and flavour associated with the product and shall be free from insect infestation, live and dead insects, insect fragments, mould or mites, and larvae; free from rodent hair and excreta; fermented and musty odour, or any objectionable odour. (3) It shall also be free from extraneous matter or any other adulterant and fungal contamination. (4) It shall conform to the following standards, namely:-
| S.No. | Requirements | Limits |
|---|---|---|
| (i) | Moisture, per cent. by mass, not more than | 8.0 |
| (ii) | Acid insoluble ash (dry basis), per cent. by mass, not more than | 0.5 |
| (iii) | Alcoholic acidity, per cent. by mass, not more than | 0.15 |
| (iv) | Crude fibre (on dry basis), per cent. by mass, not more than | 3.0 |
| (v) | Crude protein (Nx6.25), per cent. by mass(on dry basis), not less than | 20.0 |
| (vi) | Particle size* | 100 per cent. pass through 35 mesh sieve. |
| (vii) | Uric acid (mg per kg), not more than | 100 |
* Note: - The parameter “Particle size” shall not be applicable for intermediate products which are not meant for direct consumption.
</passage>
```

```
<passage n="2">
Document: nutra-2016, page 79
Clause: 8(v)
(i) The articles of food used as a formula food presented as a replacement for all meals of the daily diet for slimming, weight management and weight control purposes shall comply with the following, namely:-
(a) provide energy not less than 800 kcal (3,350 kJ) and not more than 1,200 kcal (5,020 kJ);
(b) the individual portions or servings contained in the formula food shall provide approximately one- third or one-fourth of the total energy of the food in the pack depending on whether the recommended number of portions or servings per day is three or four, as the case may be, respectively.
(ii) A formula food presented as a replacement for one or more meals of the daily diet shall comply with the following, namely:-
(a) provide energy not less than 200 kcal (835 kJ) and not more than 400 kcal (1,670 kJ) per meal;
(b) when such products are presented as a replacement for the major part of the diet, the total energy intake shall not exceed 1,200 kcal (5,020 kJ).
(iii) Not less than twenty five per cent and not more than fifty per cent of the energy available from the food, when ready-to-serve, shall be derived from its protein content and the total amount of protein shall not exceed 125 g per day.
(iv) The quality of protein shall have-
(a) the protein digestibility corrected amino acid score of 1.0 known as,the reference protein;
(b) the protein digestibility corrected amino acid score where less than 1.0, the minimum level shall be increased to compensate for the lower protein quality;
(c) the protein with a protein digestibility corrected amino acid score of 0.8 or more shall be used in a formula food for use in a weight control diet; and
</passage>
```

```
<passage n="3">
Document: labelling-2020, page 32-33
Clause: 5(3)(b) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(b) Nutritional Information per 100g or 100ml or per single consumption pack of the product and per serve percentage (%) contribution to Recommended Dietary Allowance calculated on the basis of 2000kcal energy, 67 g total fat, 22 g saturated fat, 2 g trans fat, 50 g added sugar and 2000 mg of sodium (5 g salt) requirement for average adult per day, shall be given on the label containing the following: —
(i) energy value (kcal);
(ii) the amounts of
(A) Protein (g);
(B) Carbohydrate (g) and Total Sugars (g), added sugars (g);
(C) Total fat (g), saturated fat (g), trans fat (other than naturally occurring trans fat)(g)and cholesterol (mg); Provided that the content of saturated fat and trans fat may be declared on the label as “not more than”. Provided that saturated fat and trans fat to be given only if fat content is more than 0.5%
(D) Sodium (mg);
(iii) Wherever, numerical information on vitamins and minerals is declared, it shall be expressed in metric units;
(iv) Nutrition information panel shall include the amount of food in gram (g) or millilitre (ml) for reference beside the serving measure and the number of servings in the package.
Explanation: “serving or serve size” means an amount of food customarily consumed per eating occasion or as defined on the label which is expressed in metric unit. Additionally, it may also be given in common household measures like tea spoon, table spoon, cup that is appropriate to the food. Provided that the food claimed to be enriched with nutrients, such as, minerals, proteins, vitamins, amino acids or enzymes shall give the quantities of such added nutrients on the label.
</passage>
```

## 12. hi-cont-pulse-flours (hinglish)

**Question:** Dal pe jo lead aur cadmium ki limit hai, kya wo besan ya sattu jaise dal ke aate pe bhi lagti hai?
**Meant:** Do the lead and cadmium limits for pulses also apply to pulse flours like besan or sattu?
**Searched as:** Is the lead and cadmium limit for dal also applicable to flours like besan or sattu?

**Reference:** From 1 December 2026, yes: the amendment notified on 14 May 2026 changes the Lead entry from "Pulses" to "Pulses and Pulse flours", and the Cadmium entry to "Pulses and Pulse flours, excluding soybean dry". As of November 2026 it is notified but not yet in force.

**Answer:**

1. The lead and cadmium limit for pulses and pulse flours is applicable to dal. *(cites 2)*
2. The lead and cadmium limits for besan and sattu are not specified in the regulations. *(cites 1, 3)*

```
<passage n="1">
Document: fpsfa-comp-app-a, page 37
Clause: Appendix A, 6.2.1 - Appendix A: I.FOOD CATEGORY SYSTEM > II. FOOD CATEGORY DESCRIPTIONS > Flours and starches (including soybean powder) > Flour
6.2.1 Flour Flour is produced from the milling of grain, cereals and tubers (e.g. cassava) and seeds, pith or soft core of palm tree. Includes flour pastes for bread and flour confectionery, flour for bread, pastries, noodles and pasta, and flour mixes (physical mixtures of flours from different cereal or grain sources, which are different from mixes for bakery goods (dry mixes containing flour and other ingredients, categories 7.1.6 (mixes for ordinary bakery wares) and 7.2.3 (mixes for fine bakery wares) such as Atta, besan, suji, durum wheat flour, self-rising flour, enriched flour, instantized flour, corn flour, corn meal, kuttu-ka-atta, singhade-ka-atta, roasted soybean flour, konjac flour, and maida (refined wheat flour) and sago flour.
</passage>
```

```
<passage n="2">
Document: contaminants-amd-17, page 4-5
Clause: 2
2. In the Food Safety and Standards (Contaminants, toxins and Residues) Regulations, 2011 (hereinafter referred to as the said regulations), in regulation 2.1 relating to “METAL CONTAMINANTS”, in sub- regulation 2.1.1, in clause 2,-
(a) in the Table,
(i) against serial number 1 relating to ‘Lead’, in column (2), for the word “Pulses”, the words “Pulses and Pulse flours” shall be substituted;
(ii) against serial number 3 relating to ‘Arsenic’, in column (2), for the words and brackets “Edible fats and oils (edible fats and oils not covered by individual standards)”, the words, brackets and symbol “Edible fats and oils (edible fats and oils not covered by individual standards)* ” shall be substituted;
(iii) against serial number 5 relating to ‘Cadmium’, in column (2), for the words “Pulses, excluding soybean dry”, the words “Pulses and Pulse flours, excluding soybean dry” shall be substituted;
(b) after the Table, the following shall be inserted, namely:- “*Note.- For fish oils, the Maximum level (ML) of inorganic arsenic (As-in) that is 0.1 mg/kg will be applicable. While testing, if the total arsenic concentration is below the ML for inorganic arsenic, no further testing is required, and the sample is determined to be compliant with the ML. If the total arsenic concentration is above the ML for inorganic arsenic, follow-up testing shall be done to determine if the inorganic arsenic concentration is above the ML.”.
</passage>
```

```
<passage n="3">
Document: fpsfa-comp-ch2-4, page 6
Clause: 2.4.4 - Chapter 2: FOOD PRODUCT STANDARDS > CEREALS AND CEREAL PRODUCTS > BESAN
75[2.4.4 BESAN. - (1) Besan means the product obtained by grinding dehusked Bengal gram (Cicerarietinum). It shall not contain any added colouring matter. The product shall be free from abnormal flavours, odours, living insects, filth (impurities of animal origins, including dead insects).
(2) It shall conform to the following standards, namely:-
| S. No. | Parameter | Limit |
|---|---|---|
| (1) | Moisture % by mass (Not more than) | 12.0 |
| (2) | Ash insoluble in dilute hydrochloric acid, % Not more than | 0.3 |
| (3) | Alcoholic acidity (as H2SO4) with 90 percent alcohol by mass, not more than | 0.18 |
| (4) | Protein (Nx6.25), % by mass (on dry basis), Not less than | 20.0 |
| (5) | Uric Acid, mg/kg, Not more than | 100] |
</passage>
```

## 13. hi-fpsfa-proprietary-definition (hinglish)

**Question:** Mera sattu drink mix gud aur masale wala hai, iska koi FSSAI standard nahi hai, to ye kis category mein aayega?
**Meant:** My sattu drink mix with jaggery and spices has no FSSAI product standard. How is it classified?
**Searched as:** Will a sattu drink mix with spices fall under the category of 'Food Additives'?

**Reference:** As a proprietary food: a food that hasn't been standardised under the regulations, other than novel foods, foods for special dietary uses or medical purposes, functional foods, nutraceuticals and health supplements. A standardised food that deviates from its standard's quality parameters doesn't become a proprietary food.

**Answer:**

1. No *(cites 2)*
2. Sattu is a cereal product and not a food additive. *(cites 2)*
3. The product must conform to the standards for roasted Bengal Gram Flour (Chana Sattu), which includes requirements for moisture, acid insoluble ash, alcoholic acidity, crude fibre, crude protein, and particle size. *(cites 2)*
4. The product must also be free from extraneous matter, adulterants, and fungal contamination. *(cites 2)*
5. The product is a mix of sattu with spices, which is not explicitly mentioned in the standards for roasted Bengal Gram Flour (Chana Sattu). *(cites 2)*

```
<passage n="1">
Document: fpsfa-comp-app-a, page 39
Clause: Appendix A, 6.6 - Appendix A: I.FOOD CATEGORY SYSTEM > II. FOOD CATEGORY DESCRIPTIONS > Batters
6.6 Batters Products containing flaked or ground cereal or grain that when combined with other ingredients (e.g. water, milk, egg, fats, milk solids, spices, seasonings etc.) may be used as a coating for fish or poultry and includes products sold as dry mix of cereal or grain component. Examples include idli or vada or dosa batters, upma, idli or vada or dosa mixes, pongal mix, sattu, etc., batters for breading or batters for fish or poultry etc. Doughs (e.g. for bread) are found in 7.1.4, and other mixes (e.g. for bread or cakes) are found in 7.1.6 and 7.2.3, respectively.
</passage>
```

```
<passage n="2">
Document: fpsfa-comp-ch2-4, page 78-79
Clause: 2.4.33 - Chapter 2: FOOD PRODUCT STANDARDS > CEREALS AND CEREAL PRODUCTS
2.4.33. Roasted Bengal Gram Flour (Chana Sattu)- (1) Sattu shall be obtained from clean, washed, dried and sound grains of gram (Cicer arietinum) after grinding of roasted form. (2) It shall be of uniform color, having characteristic taste, smell and flavour associated with the product and shall be free from insect infestation, live and dead insects, insect fragments, mould or mites, and larvae; free from rodent hair and excreta; fermented and musty odour, or any objectionable odour. (3) It shall also be free from extraneous matter or any other adulterant and fungal contamination. (4) It shall conform to the following standards, namely:-
| S.No. | Requirements | Limits |
|---|---|---|
| (i) | Moisture, per cent. by mass, not more than | 8.0 |
| (ii) | Acid insoluble ash (dry basis), per cent. by mass, not more than | 0.5 |
| (iii) | Alcoholic acidity, per cent. by mass, not more than | 0.15 |
| (iv) | Crude fibre (on dry basis), per cent. by mass, not more than | 3.0 |
| (v) | Crude protein (Nx6.25), per cent. by mass(on dry basis), not less than | 20.0 |
| (vi) | Particle size* | 100 per cent. pass through 35 mesh sieve. |
| (vii) | Uric acid (mg per kg), not more than | 100 |
* Note: - The parameter “Particle size” shall not be applicable for intermediate products which are not meant for direct consumption.
</passage>
```

```
<passage n="3">
Document: fpsfa-comp-app-a, page 19-20
Clause: Appendix A, 1.1.2 - Appendix A: I.FOOD CATEGORY SYSTEM > II. FOOD CATEGORY DESCRIPTIONS > Milk and dairy-based drinks > Dairy-based drinks, flavoured or fermented
52[1.1.2 Dairy-based drinks, flavoured or fermented Includes all ready-to-drink flavoured and aromatised milk-based fluid beverages and their mixes, excluding mixes for cocoa (cocoa-sugar mixtures, category 5.1.1) such as hot chocolate, chocolate malt drinks, strawberry-flavoured yoghurt drink, whey
based drinks, lactic acid bacteria drinks, and lassi (liquid obtained by whipping curd from the lactic acid fermentation of milk, and mixing with sugar or synthetic sweetener)]
</passage>
```

## 14. hi-lab-ecommerce (hinglish)

**Question:** Agar main Amazon ya Flipkart pe bechta hoon to listing mein label ki kaunsi details dikhani padengi?
**Meant:** If I sell on an e-commerce site, which label details must the product listing show before sale?
**Searched as:** What product details must appear on the label in an Amazon or Flipkart listing?

**Reference:** All the mandatory label requirements must be given to the consumer before sale, except the batch or lot number, best before, use by or expiry date, and date of manufacture or packing.

**Answer:**

1. The FSSAI logo and license number under the Act shall be displayed on the label of the food package in contrast color to the background as below: Lic. No. XXXXXXXXXXXXXX *(cites 1, 2)*
2. The FSSAI logo and license number of the brand owner shall be displayed on the label. In addition, the license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label. *(cites 1, 2)*
3. In case of imported food products, the importer shall display FSSAI logo and license number along with name and address of importer. *(cites 1, 2)*
4. Every food business operator shall display on all its premises, where food is stored, processed, distributed or sold, the Registration/Licence No. as the case may be or Food Safety Display Board if specified, along with other information as may be specified by the Food Authority from time to timeat a prominent place in the premises. *(cites 1, 2)*
5. Fortified food and organic food shall be marked with the logo as specified in schedule II of these regulations. FSSAI may specify logo for any other food as decided from time to time. *(cites 1, 2)*
6. A batch number or code number or lot number shall be declared on the label. *(cites 1, 2)*

```
<passage n="1">
Document: labelling-2020, page 35
Clause: 5 - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(7)FSSAI logo and license number.-
(a) The FSSAI logo and license number under the Act shall be displayed on the label of the food package in contrast color to the background as below: Lic. No. XXXXXXXXXXXXXX
(b) The FSSAI logo and license number of the brand owner shall be displayed on the label. In addition, the license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label.
(c) In case of imported food products, the importer shall display FSSAI logo and license number along with name and address of importer.
(d) Every food business operator shall display on all its premises, where food is stored, processed, distributed or sold, the Registration/Licence No. as the case may be or Food Safety Display Board if specified, along with other information as may be specified by the Food Authority from time to timeat a prominent place in the premises.
(e) Fortified food and organic food shall be marked with the logo as specified in schedule II of these regulations. FSSAI may specify logo for any other food as decided from time to time.
(8) Net quantity, Retail Sale Price and Consumer Care details.- Declaration and manner of declarationof Net quantity, Retail Sale Price and Consumer Care details shall be as provided in Legal Metrology Act, 2009 (1 of 2010) and the Rules made there under.
(9) Lot/Code/Batch identification.- A batch number or code number or lot number shall be declared on the label.
</passage>
```

```
<passage n="2">
Document: labelling-compendium, page 15-16
Clause: 5 - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(7) FSSAI logo and license number.-
(a) The FSSAI logo and license number under the Act shall be displayed on the label of the food package in contrast color to the background as below:
Lic. No. XXXXXXXXXXXXXX
(b) The FSSAI logo and license number of the brand owner shall be displayed on the label. In addition, the license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label.
(c) In case of imported food products, the importer shall display FSSAI logo and license number along with name and address of importer.
(d) Every food business operator shall display on all its premises, where food is stored, processed, distributed or sold, the Registration/Licence No. as the case may be or Food Safety Display Board if specified, along with other information as may be specified by the Food Authority from time to timeat a prominent place in the premises.
(e) Fortified food and organic food shall be marked with the logo as specified in 2[Schedule I] of these regulations. FSSAI may specify logo for any other food as decided from time to time.
(8) Net quantity, Retail Sale Price and Consumer Care details.- Declaration and manner of declarationof Net quantity, Retail Sale Price and Consumer Care details shall be as provided in Legal Metrology Act, 2009 (1 of 2010) and the Rules made there under.
(9) Lot/Code/Batch identification.- A batch number or code number or lot number shall be declared on the label.
</passage>
```

```
<passage n="3">
Document: labelling-amd-5, page 6
Clause: 2(c)(iv)
(iv) after sub-regulation (4), the following sub-regulation shall be inserted, namely :- “(5) General Information: (a) Information and the statements required to appear on the label by virtue of these Regulations or any other Regulations shall be clear, prominent, readily legible and applied in such a manner that any tampering with it will be evident. (b) The mandatory information required on the label under sub-regulation (1) of regulation 10 shall appear in a prominent position on the non-retail container and shall be readily accessible under normal handling and use of the container.’’ (d) in the said regulations, in Schedule-I, for the paragraph (1), the following paragraph shall be substituted, namely :- “(1) Every package of food fortified as per Food Safety and Standards (Fortification of Foods) Regulations, 2018, shall carry the words “fortified with ………… (name of the fortificant)” and the logo, as specified below, on the label and may also carry a tag line “Sampoorna Poshan Swasth Jeevan” under the logo.”; (e) in the said regulations, in Schedule-II, -
</passage>
```

## 15. hi-lic-commence-60-days (hinglish)

**Question:** Licence ke liye apply kiye 2 mahine ho gaye, abhi tak koi jawab nahi aaya. Kya main business shuru kar sakta hoon?
**Meant:** I applied for a licence two months ago and have heard nothing. Can I start my business?
**Searched as:** Can I start a business after 2 months of licence application?

**Reference:** Yes. If no licence is issued within 60 days of the completed application, and you haven't been told the application is incomplete or received an inspection report showing defects, the licensing authority can't deny you starting the business.

**Answer:**

1. Yes, but the Designated Officer may refuse to grant a licence if he is satisfied that it is necessary so to do in the interest of public health. *(cites 1)*
2. The applicant may start his food business after the expiry of the said period, which is 2 months from the date of making the application, if the Designated Officer does not issue a licence within this period. *(cites 1)*
3. However, if a licence is not issued within 60 days from the date of making the application, the applicant may commence his food business. *(cites 3)*
4. The Designated Officer shall not refuse to issue a licence but may issue an improvement notice if necessary. *(cites 1)*

```
<passage n="1">
Document: act-2006, page 30-31
Clause: 31 - Chapter VII: ENFORCEMENT OF THE ACT > Licensing and registration of food business
31. Licensing and registration of food business.
(1) No person shall commence or carry on any food business except under a licence.
(2) Nothing contained in sub-section (1) shall apply to a petty manufacturer who himself manufactures or sells any article of food or a petty retailer, hawker, itinerant vendor or a temporary stall holder or small scale or cottage or such other industries relating to food business or tiny food business operator; but they shall register themselves with such authority and in such manner as may be specified by regulations, without prejudice to the availability of safe and wholesome food for human consumption or affecting the interests of the consumers.
(3) Any person desirous to commence or carry on any food business shall make an application for grant of a licence to the Designated Officer in such manner containing such particulars and fees as may be specified by regulations.
(4) The Designated Officer on receipt of an application under sub-section (3), may either grant the licence or after giving the applicant an opportunity of being heard and for reasons to be recorded in writing, refuse to grant a licence to any applicant, if he is satisfied that it is necessary so to do in the interest of public health and shall make available to the applicant a copy of the order: Provided that if a licence is not issued within two months from the date of making the application or his application is not rejected, the applicant may start his food business after
expiry of the said period and in such a case, the Designated Officer shall not refuse to issue a licence but may, if he considers necessary, issue an improvement notice, under section 32 and follow procedures in that regard.
</passage>
```

```
<passage n="2">
Document: licensing-compendium, page 4
Clause: 2.1.2(1) - Chapter 2: LICENSING AND REGISTRATION OF FOOD BUSINESS > License for food business
Provided further that any food business operator holding Registration/License under any other Act/Order as specified under schedule 2 of the FSS Act, 2006 with no specific validity or expiry date, and otherwise entitled to obtain a license under these regulations, shall have to apply and obtain a Registration/License under these Regulations within 1[ 2[sixty months] from the date of commencement of these regulations] by paying the applicable fees. 1[Provided also that in case of difficulty, the licensing/registration authority with the approval of the Food Safety Commissioner in the State will determine the advisability of applying any specific condition keeping in view the need to ensure safety of food and public interest.
Non-compliance with above provisions by a food business operator shall attract penalty as provided under section 55 of the Act.]
</passage>
```

```
<passage n="3">
Document: licensing-compendium, page 6
Clause: 2.1.6 - Chapter 2: LICENSING AND REGISTRATION OF FOOD BUSINESS > Commencement of Business
2.1.6 Commencement of Business An applicant may commence his food business and the concerned licensing Authority shall not deny the applicant to commence such business if, from the date of making the completed application, a license is not issued within 60 days or the applicant has not received any intimation of inadequacy under Regulation 2.1.4(2) or inspection report indicating defects from the concerned Licensing Authority under Regulation 2.1.4(4)
</passage>
```

## 16. hi-lic-validity (hinglish)

**Question:** FBO ka FSSAI licence kitne saal valid rehta hai, renew kab karwana padta hai?
**Meant:** How long is an FSSAI licence valid before it has to be renewed?
**Searched as:** How long is an FBO's FSSAI licence valid for and when does it need to be renewed?

**Reference:** Since the amendment of 10 March 2026 (in force on publication), a licence or registration stays valid unless suspended, cancelled or surrendered; there is no fixed term to renew. If the annual licence or registration fee isn't paid, or a return isn't filed on time, it is deemed suspended until the fee or return is submitted with the penalty. The earlier rule (a term of 1 to 5 years, renewed at least 30 days before expiry, with a late fee of Rs 100 a day) no longer applies.

**Answer:**

1. An FBO's FSSAI licence is valid for a period of 1 to 5 years as chosen by the Food Business Operator. *(cites 1, 2, 3)*
2. The licence needs to be renewed 30 days prior to the expiry date indicated in the license. *(cites 1, 2)*
3. If the renewal application is filed beyond the period mentioned, a late fee of Rs 100 per day for each day of delay shall be applicable. *(cites 1, 2)*
4. If the renewal application is not filed within the period mentioned, the licence shall expire and the Food Business Operator shall stop all business activity at the premises. *(cites 1, 2)*

```
<passage n="1">
Document: licensing-2011, page 4
Clause: 2.1.7 - Chapter 2: LICENSING AND REGISTRATION OF FOOD BUSINESS > Validity and Renewal of Registration and License
2.1.7 Validity and Renewal of Registration and License
(1) A Registration or license granted under these Regulations shall be valid and subsisting, unless otherwise specified, for a period of 1 to 5 years as chosen by the Food Business Operator, from the date of issue of registration or license subject to remittance of fee applicable for the period and compliance with all conditions of license.
(2) Any application for the renewal of a registration or license granted under these Regulations shall be made in Form A or B of Schedule 2, as the case may be, not later than 30 days prior to the expiry date indicated in the license.
(3) The Registration or License shall continue to be in force till such time that the orders are passed on the renewal application which in no case shall be beyond 30 days from the date of expiry of registration or license.
(4) Any renewal application filed beyond the period mentioned under Regulation 2.1.7 (2) above but before the expiry date, shall be accompanied by a late fee of Rs 100 per day for each day of delay.
(5) Any Registration or license for which renewal has not been applied for within the period mentioned in Regulation 2.1.7 (2) or 2.1.7 (4) above shall expire and the Food Business Operator shall stop all business activity at the premises. The Food Business Operator will have to apply for fresh Registration or license as provided in Regulation 2.1.1 and 2.1.3 as the case may be, if it wants to restart the business.
</passage>
```

```
<passage n="2">
Document: licensing-compendium, page 6-7
Clause: 2.1.7 - Chapter 2: LICENSING AND REGISTRATION OF FOOD BUSINESS > Validity and Renewal of Registration and License
2.1.7 Validity and Renewal of Registration and License
(1) A Registration or license granted under these Regulations shall be valid and subsisting, unless otherwise specified, for a period of 1 to 5 years as chosen by the Food Business Operator, from the date of issue of registration or license subject to remittance of fee applicable for the period and compliance with all conditions of license.
(2) Any application for the renewal of a registration or license granted under these Regulations shall be made in Form A or B of Schedule 2, as the case may be, not later than 30 days prior to the expiry date indicated in the license.
(3) The Registration or License shall continue to be in force till such time that the orders are passed on the renewal application which in no case shall be beyond 30 days from the date of expiry of registration or license.
(4) Any renewal application filed beyond the period mentioned under Regulation 2.1.7 (2) above but before the expiry date, shall be accompanied by a late fee of Rs 100 per day for each day of delay. 1[Provided that in case of registration, late fee of Rs. 100 per day for each day of delay shall not be applicable]
(5) Any Registration or license for which renewal has not been applied for within the period mentioned in Regulation 2.1.7 (2) or 2.1.7 (4) above shall expire and the Food Business Operator shall stop all business activity at the premises. The Food Business Operator will have to apply for fresh Registration or license as provided in Regulation 2.1.1 and 2.1.3 as the case may be, if it wants to restart the business.
</passage>
```

```
<passage n="3">
Document: licensing-2011, page 11
Clause: Form B, 14 - Form B > In case of renewal or transfer of license granted under other laws as per proviso to Regulation 5(1)
14. In case of renewal or transfer of license granted under other laws as per proviso to Regulation 5(1) - period for which license required ( 1 to 5 years) ____________
</passage>
```

## 17. lab-brand-owner-licence (answerable)

**Question:** A contract manufacturer makes my product. Whose FSSAI licence number goes on the label?

**Reference:** The FSSAI logo and licence number of the brand owner must be on the label, and the licence number of the manufacturer (or marketer, packer or bottler) too, if different from the brand owner.

**Answer:**

1. The FSSAI logo and license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label. *(cites 2, 3)*
2. The FSSAI logo and license number of the brand owner shall be displayed on the label. In addition, the license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label. *(cites 2, 3)*
3. The FSSAI logo and license number under the Act shall be displayed on the label of the food package in contrast color to the background as below: Lic. No. XXXXXXXXXXXXXX *(cites 2, 3)*
4. The license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label. *(cites 2, 3)*
5. The FSSAI logo and license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label. This is in addition to the FSSAI logo and license number of the brand owner. *(cites 2, 3)*

```
<passage n="1">
Document: faq-labelling, page 5
Clause: 34
34. Whether the name and complete address of all manufacturing units along with the licence number is to be declared on label? Sub-regulation 5 (6)(a) of Food Safety and Standards (Labelling and Display) Regulations, 2020 stipulates the requirement of the name and complete address of the brand owner only, on the label whether or not, he himself is the manufacturer, marketer, packer or bottler, as the case may be. Also, as stipulated in sub-regulation 5 (7)(b) of the said Regulations, the FSSAI logo and license number of the brand owner along with the license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label.
</passage>
```

```
<passage n="2">
Document: labelling-2020, page 35
Clause: 5 - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(7)FSSAI logo and license number.-
(a) The FSSAI logo and license number under the Act shall be displayed on the label of the food package in contrast color to the background as below: Lic. No. XXXXXXXXXXXXXX
(b) The FSSAI logo and license number of the brand owner shall be displayed on the label. In addition, the license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label.
(c) In case of imported food products, the importer shall display FSSAI logo and license number along with name and address of importer.
(d) Every food business operator shall display on all its premises, where food is stored, processed, distributed or sold, the Registration/Licence No. as the case may be or Food Safety Display Board if specified, along with other information as may be specified by the Food Authority from time to timeat a prominent place in the premises.
(e) Fortified food and organic food shall be marked with the logo as specified in schedule II of these regulations. FSSAI may specify logo for any other food as decided from time to time.
(8) Net quantity, Retail Sale Price and Consumer Care details.- Declaration and manner of declarationof Net quantity, Retail Sale Price and Consumer Care details shall be as provided in Legal Metrology Act, 2009 (1 of 2010) and the Rules made there under.
(9) Lot/Code/Batch identification.- A batch number or code number or lot number shall be declared on the label.
</passage>
```

```
<passage n="3">
Document: labelling-compendium, page 15-16
Clause: 5 - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(7) FSSAI logo and license number.-
(a) The FSSAI logo and license number under the Act shall be displayed on the label of the food package in contrast color to the background as below:
Lic. No. XXXXXXXXXXXXXX
(b) The FSSAI logo and license number of the brand owner shall be displayed on the label. In addition, the license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label.
(c) In case of imported food products, the importer shall display FSSAI logo and license number along with name and address of importer.
(d) Every food business operator shall display on all its premises, where food is stored, processed, distributed or sold, the Registration/Licence No. as the case may be or Food Safety Display Board if specified, along with other information as may be specified by the Food Authority from time to timeat a prominent place in the premises.
(e) Fortified food and organic food shall be marked with the logo as specified in 2[Schedule I] of these regulations. FSSAI may specify logo for any other food as decided from time to time.
(8) Net quantity, Retail Sale Price and Consumer Care details.- Declaration and manner of declarationof Net quantity, Retail Sale Price and Consumer Care details shall be as provided in Legal Metrology Act, 2009 (1 of 2010) and the Rules made there under.
(9) Lot/Code/Batch identification.- A batch number or code number or lot number shall be declared on the label.
</passage>
```

## 18. lab-letter-height (answerable)

**Question:** What is the minimum height of letters and numerals on a principal display panel of 150 square cm?

**Reference:** 1 mm in the normal case and 2 mm when blown, formed, moulded or perforated on the container (Table I for panels up to 200 cm2, as substituted by the 2022 amendment; the 2020 text had a band up to 100 cm2). Net quantity, retail price, dates and consumer care details follow the Legal Metrology rules instead.

**Answer:**

1. The minimum height of letters and numerals on a principal display panel of 150 square cm is 3 mm. *(cites 2)*
2. The minimum height of letters and numerals on a principal display panel of 150 square cm is not specified in the passages. *(cites nothing)*

```
<passage n="1">
Document: labelling-compendium, page 20-21
Clause: 6(3) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Principal display panel
(3) The height of any numeral and letter required under these regulations, on the principal display panel shall be as shown in table below: 2[Table I
| Area of Principal Display Panel | Minimum Height of numeral and letter in mm |  |
|---|---|---|
| Area of Principal Display Panel | Normal case | When Blown, formed Moulded, or perforated on container |
| Upto 200 cm2 | 1 | 2 |
| Above 200 cm2 upto 500 cm2 | 2 | 4 |
| Above 500 cm2 upto 2500 cm2 | 3 | 5 |
| Above 2500 cm2 | 6 | 8] |
Provided that the size of numeral and/or letters required for declaration of net weight, retail sale price, date of expiry or best before or the use by date (wherever and as applicable) and Consumer care details on the principal display panel shall be as provided in the Legal Metrology Act, 2009 (1 of 2010) and the rules made there under.
2[Provided further that the size of numeral or letter required for all declarations under these regulations on the crown or closure of returnable glass bottle shall not be less than 1 mm.] The width of the letter or numeral shall not be less than one-third of its height, but this proviso shall not apply in the case of numeral “1” and letters i, I and l.
</passage>
```

```
<passage n="2">
Document: labelling-2020, page 37
Clause: 6(3) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Principal display panel
(3) The height of any numeral and letter required under these regulations, on the principal display panel shall be as shown in table below: TABLE I
| SI. No. | Area of Principal Display Panel | Minimum Height of numeral and letter in mm |  |
|---|---|---|---|
| SI. No. | Area of Principal Display Panel | Normal Case | When Blown, formed Moulded, or perforated on container |
| 1. | Upto 100 cm2 | 1 | 2 |
| 2. | Above 100 cm2 upto 500 cm2 | 2 | 4 |
| 3. | Above 500 cm2 upto 2500 cm2 | 4 | 6 |
| 4. | Above 2500 cm2 | 6 | 8 |
Provided that the size of numeral and/or letters required for declaration of net weight, retail sale price, date of expiry or best before or the use by date (wherever and as applicable) and Consumer care details on the principal display panel shall be as provided in the Legal Metrology Act, 2009 (1 of 2010) and the rules made there under. The width of the letter or numeral shall not be less than one-third of its height, but this proviso shall not apply in the case of numeral “1” and letters i, I and l.
</passage>
```

```
<passage n="3">
Document: labelling-amd-2, page 4-5
Clause: 2
(2) in regulation 6, in sub-regulation (3), -
(i) for Table I the following Table shall be substituted, namely, -
TABLE I
| Area of Principal Display Panel | Minimum Height of numeral and letter in mm |  |
|---|---|---|
| Area of Principal Display Panel | Normal case | When Blown, formed Moulded, or perforated on container |
| Upto 200 cm2 | 1 | 2 |
| Above 200 cm2 upto 500 cm2 | 2 | 4 |
| Above 500 cm2 upto 2500 cm2 | 3 | 5 |
| Above 2500 cm2 | 6 | 8 |
(ii) After first proviso the following proviso shall be inserted, - “Provided further that the size of numeral or letter required for all declarations under these regulations on the crown or closure of returnable glass bottle shall not be less than 1 mm.”
(3) in regulation 8, after sub-regulation (1), the following shall be inserted, namely: - “(1) (a) The 'date of manufacture' and „Use by Date or Expiry Date‟ may not be required to be mentioned on the package having surface area of less than thirty square centimetres but this information shall be given on the multi-unit packages.;”
(4) in Schedule II, -
(i) in clause „1‟, -
(a) in sub-clause (1), in the Table, in serial no. „3‟, in column 3, the proviso “provided if caffeine is added in the products, the quantity of the added caffeine (in ppm) shall also be declared in the list of ingredients” shall be deleted.
(b) in sub- clause (6), -
(A) the word “OR” shall be omitted;
(B) after the words “CRUSH THE BOTTLE AFTER USE” the word “OR” shall be inserted. ARUN SINGHAL, Chief Executive Officer [ADVT.-III/4/Exty./262/2022-23] Note : The principal regulation was published in the Gazette of India, Extraordinary Part III, Section 4, vide notification number F. No. 1-94/FSSAI/SP(Labelling)/2014 (Pt-2), dated the 17th November, 2020 and subsequently amended vide notification numbers. F. No. Std/SP-08/A-1.2019/N-02, dated the 10th September, 2021.
</passage>
```

## 19. lab-may-contain (answerable)

**Question:** How do I label an allergen that isn't an ingredient but could get in through cross contamination on a shared line?

**Reference:** Allergens that may be present because of cross contamination may be declared separately as "May Contain ..." followed by the name of the allergen. This isn't needed for oils and distilled alcoholic beverages made from these ingredients, or where the product itself is the allergen.

**Answer:**

1. The format given in clause 5(14) is for illustration purpose, and any other format that conveys similar meaning may be used. *(cites 3)*
2. The declaration should be made using the format 'May Contain traces of (name of allergen)' or 'Manufactured in the same facility which processes (name of allergen)' etc. *(cites 3)*
3. This declaration is not required in case of oils derived from the ingredients. *(cites 2)*
4. The declaration is required in case of cross contamination which are known to cause allergy. *(cites 2)*
5. The declaration is not required in case of raw agricultural commodities. *(cites 2)*

```
<passage n="1">
Document: labelling-compendium, page 18-19
Clause: 5(14) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(14) Declaration regarding Food allergen: The following foods and ingredients which are known to cause allergy shall be declared separately as Contains............................ (Name of allergy causing ingredients)
(i) Cereals containing gluten; i.e., wheat, rye, barley, oats, spelt or their hybridized strains and products of these (To be declared as name of the cereal); 2[except
(a) wheat based glucose syrups including dextrose*;
(b) wheat based maltodextrins*;
(c) glucose syrups based on barley;
(d) cereals used for making alcoholic distillates including ethyl alcohol of agricultural origin; Note: * The products thereof, provided these ingredients have been assessed as safe and gluten shall not be more than 20 mg/kg.]
(ii) Crustacean and their products (To be declared as Crustacean);
(iii) Milk & Milk products (To be declared as Milk);
(iv) Eggs and egg products (To be declared as Egg);
(v) Fish and fish products (To be declared as Fish);
(vi) Peanuts, tree nuts (e.g. almonds, walnuts, pistachio, cashew nuts) and their products (To be declared as Nut);
(vii) Soybeans and their products (To be declared as Soy);
(viii) Sulphite in concentrations of 10mg/kg or more (To be declared as sulphite)
Provided that in case presence of ingredients due to cross contamination which are known to cause allergy may be declared separately as May Contains.......................... (Name of allergy causing ingredients). 2[Provided further that this declaration is not required in case of oils and distilled alcoholic beverages derived from these ingredients and where the product itself is a food allergen.] Raw agricultural commodities are exempted from the allergen labelling requirements.
</passage>
```

```
<passage n="2">
Document: labelling-2020, page 36-37
Clause: 5 - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(12) Country of Origin for Imported Foods-
(a) The country of origin of the food shall be declared on the label of food imported into India.
(b) When a food undergoes processing in a second country which changes its nature, the country in which the processing is performed resulting in change in HS Code at the 6 digit level shall be considered to be the county of origin for the purposes of labelling.
(13) Instructions for use.-
(a) Instructions for use, including reconstitution, where applicable, shall be included on the label, to ensure proper utilization of the food or where such food requires directions for reasons for health and safety (e.g. ‘Refrigerate after opening’).
(14) Declaration regarding Food allergen: The following foods and ingredients which are known to cause allergy shall be declared separately as Contains............................ (Name of allergy causing ingredients)
(i) Cereals containing gluten; i.e., wheat, rye, barley, oats, spelt or their hybridized strains and products of these (To be declared as name of the cereal);
(ii) Crustacean and their products (To be declared as Crustacean);
(iii) Milk & Milk products(To be declared as Milk);
(iv) Eggs and egg products (To be declared as Egg);
(v) Fish and fish products (To be declared as Fish);
(vi) Peanuts, tree nuts (e.g. almonds, walnuts, pistachio, cashew nuts) and their products (To be declared as Nut);
(vii) Soybeans and their products (To be declared as Soy);
(viii)Sulphite in concentrations of 10mg/kg or more (To be declared as sulphite) Provided that in case presence of ingredients due to cross contamination which are known to cause allergy may be declared separately as May Contains.......................... (Name of allergy causing ingredients). Provided further that this declaration is not required in case of oils derived from these ingredients.” Raw agricultural commodities are exempted from the allergen labelling requirements.
</passage>
```

```
<passage n="3">
Document: faq-labelling, page 5
Clause: 29
29. For declaration of allergens which arise due to cross contamination, the illustration format ‘May contain…. (Name of allergen) as specified in clause 5(14) shall only be used? No, the format given there in is for illustration purpose. Any other format that conveys similar meaning may be provided e.g., ‘May Contain traces of (name of allergen)’, ‘Manufactured in the same facility which processes (name of allergen)’ etc. may be used.
</passage>
```

## 20. lab-multigrain-bread (answerable)

**Question:** How much grain other than wheat must a bread contain to be sold as multigrain bread?

**Reference:** At least 20% of the flour must be grains other than wheat (calculated on 100 g flour); in the first year of enforcement the minimum was 10%. This was added to Schedule II by the 2022 amendment, in force from 1 May 2023.

**Answer:**

1. Minimum 20% should be grains other than wheat *(cites 1, 2, 3)*
2. In the 1st year of enforcement, the minimum amount is 10% *(cites 3)*
3. The calculation of specialty ingredient is on 100g flour basis *(cites 2, 3)*

```
<passage n="1">
Document: labelling-amd-3, page 4-5
Clause: 2(ii)
(ii) In paragraph 2, after sub- paragraph 2.5, the following sub- paragraph shall be inserted, namely: - “2.6 Labelling of various types of bread The nomenclature of various breads mentioned in column (2) shall comply with requirements mentioned in columns (3) and (4) of the table below:
| S. No. (1) | Name of Bread (2) | Specialty Ingredient (3) | Minimum amount of Specialty Ingredient as % of Flour (4) |
|---|---|---|---|
| 1. | Whole Wheat Bread | Whole wheat flour (Atta) | Whole wheat flour should be at least 75% |
| 2. | Wheat Bread or Brown Bread | Whole wheat flour (Atta) | Whole wheat flour should be at least 50% |
| 3. | White bread | Refined wheat flour (Maida) | - |
| 4. | Multigrain Bread | Food grains permitted under FSS (Food Product Standards & Food Additives) Regulations, 2011 | Minimum 20% should be grains other than wheat* |
| 5. | Specialty Bread | Specialty ingredient that must be present in case a prefix is added to the term “bread” on the label |  |
| (a) | Milk bread | Milk solids | 6% |
| (b) | Honey bread | Honey | 5% |
| (c) | Cheese bread | Cheese | 10% |
| (d) | Oatmeal bread | Oats | 15% |
| (e) | Cracked wheat /Dhalia bread | Cracked wheat/Dhalia | 15% |
| (f) | Bread with wheat germ | Wheat germ | 2% |
| (g) | Egg bread | Edible Whole Egg solids | 1.5% |
| (h) | Fruit bread or loaf | Candied Fruit | 10% |
| (i) | Triticale bread | Triticale flour | 20% |
| (j) | Rye bread | Rye flour | 20% |
| (k) | Raisin bread | Raisins | 10% |
| (l) | Bran bread | Edible Bran | 5% |
| (m) | Protein enriched bread (Protein prachur bread) | Edible Protein | 15% Protein |
| (n) | Bread such as Garlic bread, masala bread, oregano bread etc. | Garlic, Oregano etc. | 2% |
| (o) | Bread with seeds such as flax seeds, sesame seeds, pumpkin seeds etc. | Flax Seeds, sesame seeds, pumpkin seeds etc. | 5% |
</passage>
```

```
<passage n="2">
Document: labelling-compendium, page 37-38
Clause: Schedule II, 2.6 - Schedule II > Specific requirements/ restrictions on manner of labelling > Labelling of various types of bread
3[2.6 Labelling of various types of bread The nomenclature of various breads mentioned in column (2) shall comply with requirements mentioned in columns (3) and (4) of the table below:
| S. No. (1) | Name of Bread (2) | Specialty Ingredient (3) | Minimum amount of Special ty Ingredient as % of Flour (4) |
|---|---|---|---|
| 1. | Whole Wheat Bread | Whole wheat flour (Atta) | Whole wheat flour should be at least 75% |
| 2. | Wheat Bread or Brow n Bread | Whole wheat flour (Atta) | Whole wheat flour should be a t least 50% |
| 3. | White bread | Refined wheat flour (Maida) | - |
| 4. | Multigrain Bread | Food grains permitted under FS S (Food Product Standards & Fo od Additives) Regulations, 201 1 | Minimum 20% should be grai ns other than wheat* |
| 5. | Specialty Bread | Specialty ingredient that must be present in case a prefix is add ed to the term “bread” on the label |  |
| (a) | Milk bread | Milk solids | 6% |
| (b) | Honey bread | Honey | 5% |
| (c) | Cheese bread | Cheese | 10% |
| (d) | Oatmeal bread | Oats | 15% |
| (e) | Cracked wheat /Dhali a bread | Cracked wheat/Dhalia | 15% |
| (f) | Bread with wheat ger m | Wheat germ | 2% |
| (g) | Egg bread | Edible Whole Egg solids | 1.5% |
| (h) | Fruit bread or loaf | Candied Fruit | 10% |
| (i) | Triticale bread | Triticale flour | 20% |
| (j) | Rye bread | Rye flour | 20% |
| (k) | Raisin bread | Raisins | 10% |
| (l) | Bran bread | Edible Bran | 5% |
| (m) | Protein enriched brea d (Protein prachur br ead) | Edible Protein | 15% Protein |
| (n) | Bread such as Garlic bread, masala bread, oregano bread etc. | Garlic, Oregano etc. | 2% |
| (o) | Bread with seeds such as flax seeds, sesame seeds, pumpkin seeds etc. | Flax Seeds, sesame seeds, pumpkin seeds etc. | 5% |
Note: The calculation of specialty ingredient is on 100g flour basis.
</passage>
```

```
<passage n="3">
Document: labelling-amd-3, page 5
Clause: 2(ii)
Note: The calculation of specialty ingredient is on 100g flour basis. *The Minimum amount of Specialty Ingredient in case of Multigrain Bread shall be minimum 10% in the 1st year of enforcement and thereafter it shall be 20%.” S GOPALAKRISHNAN, Chief Executive Officer [ADVT.-III/4/Exty./329/2022-23]
</passage>
```

## 21. lab-nutrient-tolerance (answerable)

**Question:** How much lower than the declared value can a nutrient test during the product's shelf life?

**Reference:** The declared quantity of a nutrient has a tolerance of at most minus 10 per cent of the value on the label, at any point within the declared shelf life.

**Answer:**

1. The compliance to quantity of declared nutrients on the label shall have the tolerance of maximum minus 10 percent of the value for that nutrient declared on the label at any point in time within declared shelf life of the product. *(cites 1, 2)*

```
<passage n="1">
Document: labelling-2020, page 33-34
Clause: 5(3) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(d) The compliance to quantity of declared nutrients on the label shall have the tolerance of maximum minus 10 percent of the value for that nutrient declared on the label at any point in time within declared shelf life of the product.
(e) Calculation of Nutrients:
(i) Calculation of Energy: The amount of energy to be listed should be calculated by using the following conversion factors:
(A) Carbohydrates 4 kcal/g
(B) Polyols except Erythritol 2 kcal/g
| (C) Erythritol | 0kcal/g |
|---|---|
| (D) Protein | 4 kcal/g |
| (E) Fat | 9 kcal/g |
| (F) Alcohol (Ethanol) | 7 kcal/g |
| (G) Organic acid | 3 kcal/g |
| (H)Dietary fibre | 2kcal/g |
(ii) Calculation of Protein - The amount of protein to be listed should be calculated using the formula: Protein = Total Kjeldahl Nitrogen x 6.25 (Unless a different factor scientifically justified, may be used) Provided that for calculating protein content in milk a conversion factor of 6.38 needs to be used.
(f) Nutritional information may additionally be provided in the form of Barcode/Global Trade Identification Number (GTIN).
</passage>
```

```
<passage n="2">
Document: labelling-compendium, page 12-13
Clause: 5(3) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(d) The compliance to quantity of declared nutrients on the label shall have the tolerance of maximum minus 10 percent of the value for that nutrient declared on the label at any point in time within declared shelf life of the product.
(e) Calculation of Nutrients:
(i) Calculation of Energy: The amount of energy to be listed should be calculated by using the following conversion factors:
| (A) Carbohydrates | 4 kcal/g |
|---|---|
| (B) Polyols except Erythritol | 2 kcal/g |
| (C) Erythritol | 0kcal/g |
| (D) Protein | 4 kcal/g |
| (E) Fat | 9 kcal/g |
| (F) Alcohol (Ethanol) | 7 kcal/g |
| (G) Organic acid | 3 kcal/g |
| (H)Dietary fibre | 2kcal/g |
(ii) Calculation of Protein - The amount of protein to be listed should be calculated using the formula: Protein = Total Kjeldahl Nitrogen x 6.25 (Unless a different factor scientifically justified, may be used) Provided that for calculating protein content in milk a conversion factor of 6.38 needs to be used.
(f) Nutritional information may additionally be provided in the form of Barcode/Global Trade Identification Number (GTIN).
</passage>
```

```
<passage n="3">
Document: nutra-compendium, page 34
Clause: Schedule I - Schedule I
Note- Suitable esters and salts of vitamins and salts and chelates of minerals may be used Amendment for substitution of highlighted provision 1[Suitable esters, derivatives and salts of vitamins and salts and chelates of minerals may be used. Food business operator shall notify in writing to Food Authority, whenever they use such esters, salts, chelates and derivatives. FBOs shall be required to submit additional safety data/information when requested by the Food Authority for such cases.] [Amendment in force from 6th September, 2021; FBOs to comply with the provisions by 1st April, 2022]
| Table C. Permissible overages* |  |  |
|---|---|---|
| S.No. | Micronutrient | Overage (per cent) |
| 1. | Vitamin A | 30 |
| 2. | Vitamin C | 20 |
| 3. | Vitamin D | 30 |
| 4. | Vitamin E | 10 |
| 5. | Thiamine (vitamin B1) | 25 |
| 6. | Riboflavin (vitamin B2) | 25 |
| 7. | Niacin (vitamin B3) | 10 |
| 8. | Vitamin B6 | 25 |
| 9. | Vitamin B12 | 25 |
| 10. | Folic acid | 25 |
| 11. | Pantothenic acid | 10 |
| 12. | Vitamin K1 | 30 |
| 13. | Minerals | 10 |
| 14. | Iodine | 20 |
* Overage means the amount of excess nutrients added above label claim during manufacture as a means of maintaining at least the claimed amount of the ingredient(s) for the normal shelf life of the product to compensate for the expected manufacturing / storage loss and to allow for variation in assay performance. Where overages are more than those listed in Schedule I, Table C, the same shall be scientifically substantiated.
</passage>
```

## 22. lab-nutrients-list (answerable)

**Question:** Which nutrients have to be listed in the nutrition information on a packaged food?

**Reference:** Per 100 g or 100 ml (or per single consumption pack) and per serve: energy (kcal), protein (g), carbohydrate (g), total sugars (g), added sugars (g), total fat (g), saturated fat (g), trans fat (g), cholesterol (mg) and sodium (mg).

**Answer:**

1. The following nutrients have to be listed in the nutrition information on a packaged food: energy, protein, carbohydrates, total fat, saturated fat, trans fat, cholesterol, sodium, and added sugars. *(cites 3, 2)*
2. The amounts of protein, carbohydrates, and added sugars must be declared in grams (g). *(cites 3, 2)*
3. The amounts of total fat, saturated fat, and trans fat may be declared, but only if the fat content is more than 0.5%. *(cites 3, 2)*
4. The amounts of cholesterol and sodium must be declared in milligrams (mg). *(cites 3, 2)*
5. The amounts of vitamins and minerals must be declared in metric units, if declared at all. *(cites 3, 2)*

```
<passage n="1">
Document: labelling-2020, page 33-34
Clause: 5(3) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(d) The compliance to quantity of declared nutrients on the label shall have the tolerance of maximum minus 10 percent of the value for that nutrient declared on the label at any point in time within declared shelf life of the product.
(e) Calculation of Nutrients:
(i) Calculation of Energy: The amount of energy to be listed should be calculated by using the following conversion factors:
(A) Carbohydrates 4 kcal/g
(B) Polyols except Erythritol 2 kcal/g
| (C) Erythritol | 0kcal/g |
|---|---|
| (D) Protein | 4 kcal/g |
| (E) Fat | 9 kcal/g |
| (F) Alcohol (Ethanol) | 7 kcal/g |
| (G) Organic acid | 3 kcal/g |
| (H)Dietary fibre | 2kcal/g |
(ii) Calculation of Protein - The amount of protein to be listed should be calculated using the formula: Protein = Total Kjeldahl Nitrogen x 6.25 (Unless a different factor scientifically justified, may be used) Provided that for calculating protein content in milk a conversion factor of 6.38 needs to be used.
(f) Nutritional information may additionally be provided in the form of Barcode/Global Trade Identification Number (GTIN).
</passage>
```

```
<passage n="2">
Document: labelling-compendium, page 11
Clause: 5(3)(b)(iv) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(iv) Nutrition information panel shall include the amount of food in gram (g) or millilitre (ml) for reference beside the serving measure and the number of servings in the package. Explanation: “serving or serve size” means an amount of food customarily consumed per eating occasion or as defined on the label which is expressed in metric unit. Additionally, it may also be given in common household measures like tea spoon, table spoon, cup that is appropriate to the food. Provided that the food claimed to be enriched with nutrients, such as, minerals, proteins, vitamins, amino acids or enzymes shall give the quantities of such added nutrients on the label.
</passage>
```

```
<passage n="3">
Document: labelling-2020, page 32-33
Clause: 5(3)(b) - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(b) Nutritional Information per 100g or 100ml or per single consumption pack of the product and per serve percentage (%) contribution to Recommended Dietary Allowance calculated on the basis of 2000kcal energy, 67 g total fat, 22 g saturated fat, 2 g trans fat, 50 g added sugar and 2000 mg of sodium (5 g salt) requirement for average adult per day, shall be given on the label containing the following: —
(i) energy value (kcal);
(ii) the amounts of
(A) Protein (g);
(B) Carbohydrate (g) and Total Sugars (g), added sugars (g);
(C) Total fat (g), saturated fat (g), trans fat (other than naturally occurring trans fat)(g)and cholesterol (mg); Provided that the content of saturated fat and trans fat may be declared on the label as “not more than”. Provided that saturated fat and trans fat to be given only if fat content is more than 0.5%
(D) Sodium (mg);
(iii) Wherever, numerical information on vitamins and minerals is declared, it shall be expressed in metric units;
(iv) Nutrition information panel shall include the amount of food in gram (g) or millilitre (ml) for reference beside the serving measure and the number of servings in the package.
Explanation: “serving or serve size” means an amount of food customarily consumed per eating occasion or as defined on the label which is expressed in metric unit. Additionally, it may also be given in common household measures like tea spoon, table spoon, cup that is appropriate to the food. Provided that the food claimed to be enriched with nutrients, such as, minerals, proteins, vitamins, amino acids or enzymes shall give the quantities of such added nutrients on the label.
</passage>
```

## 23. lab-nutrition-exempt-single (answerable)

**Question:** Is a single-ingredient product exempt from the nutrition information table?

**Reference:** Today, unprocessed products that comprise a single ingredient are exempt. The First Amendment Regulations, 2026 (in force on 1 July 2027) replace this with "raw agricultural minimally processed products such as wheat, rice, cereals, pulses, fruits and vegetables and/or products that comprise a single ingredient", where minimal processing includes cleaning, grinding, refrigeration, pasteurisation, fermentation, freezing and vacuum packing.

**Answer:**

1. No, such products are not single ingredient products. *(cites 1)*
2. Raw agricultural minimally processed products and/or products that comprise a single ingredient are exempted from declaration of Nutritional Information. *(cites 2)*
3. However, fortified single ingredient foods such as oil, flours etc. are exempted from declaring number of servings and %contribution to RDA. *(cites 3)*

```
<passage n="1">
Document: faq-labelling, page 2
Clause: 12
12. Whether oil will be single ingredient product if it is fortified or enriched or added with vitamin or minerals or approved additives, any other healthy ingredients? No, such products are not single ingredient products. Therefore, they won’t be exempted from declaration of Nutritional information.
</passage>
```

```
<passage n="2">
Document: faq-labelling, page 5
Clause: 30
30. Whether nutritional information (NI) needs to be declared on products such as sugar, jaggery, cereals, pulses? To bring clarity in concerned clause in FSS (Labelling & Display) Regulations, 2020, Authority has approved to exempt Raw agricultural minimally processed products and/or products that comprise a single ingredient from declaration of Nutritional Information. Explanation: Minimally processed foods are the ones that are slightly altered for the main purpose of preservation but which do not substantially change the nutritional content of the food. This may involve cleaning and removing inedible or unwanted parts, grinding, refrigeration, pasteurization, fermentation, freezing, and vacuum-packaging.”
</passage>
```

```
<passage n="3">
Document: faq-labelling, page 2
Clause: 13
13. Whether number of servings and %contribution RDA needs to be declared in case of fortified single ingredient foods such as oil, flours etc.? No, fortified single ingredient foods such as oil, flours etc. are exempted from declaring number of servings and %contribution to RDA.
</passage>
```

## 24. lic-fifo-retailers (answerable)

**Question:** Do retailers have to follow first-in-first-out or first-expire-first-out for stock?

**Reference:** No. Since the amendment of 23 June 2026, storage of raw materials, ingredients and products must follow First In First Out and First Expire First Out, but that requirement doesn't apply to retailers.

**Answer:**

1. Retailers are exempt from following the First in, First Out (FIFO) and First Expire First Out (FEFO) stock rotation system. *(cites 2)*
2. The storage of raw materials, ingredients, work-in-progress and processed/cooked or packaged food products shall be subject to FIFO (First in, First Out), FEFO (First Expire First Out) stock rotation system as applicable. *(cites 1, 3)*
3. This exemption does not apply to non-manufacturing food businesses. *(cites 2)*

```
<passage n="1">
Document: licensing-compendium, page 48
Clause: Schedule 4, 5.2.5 - Schedule 4 > Part II > Storage of raw materials and food > Storage of raw materials, ingredients, work-in-progress and processed /
5.2.5 Storage of raw materials, ingredients, work-in-progress and processed / cooked or packaged food products shall be subject to FIFO (First in, First Out), FEFO (First Expire First Out) stock rotation system as applicable.
</passage>
```

```
<passage n="2">
Document: licensing-amd-5, page 3
Clause: 2
2. In the Food Safety and Standards (Licensing and Registration of Food Business) Regulations, 2011,-
(a) in Schedule 2, in Annexure 3 under the heading of Conditions of License, for serial number 8 and entries relating thereto, the following shall be substituted, namely:- “8. Maintain daily records of production, raw materials utilization separately: Provided that this condition shall not be applicable to non-manufacturing food businesses.”;
(b) in Schedule 4, in Part-II, in heading of General Requirements on Hygienic and Sanitary Practices to be followed by all Food Business Operators applying for License, under sub-heading FOOD OPERATIONS AND CONTROLS, for paragraph 5.2.5, the following requirement shall be substituted, namely:- “5.2.5 The storage of raw materials, ingredients, work-in-progress and processed or cooked or packaged food products shall be subjected to First in First out, First Expire First Out, which shall not be applicable to retailers.”. RAJIT PUNHANI, Chief Executive Officer [ADVT.-III/4/Exty./187/2026-27]
</passage>
```

```
<passage n="3">
Document: licensing-2011, page 28
Clause: Schedule 4, 1.3 - Schedule 4 > Part II
Raw materials and food shall be stored in separate areas from printed packaging materials, stationary, hardware and cleaning materials / chemicals. 5.2.4 Raw food, particularly meat, poultry and seafood products shall be cold stored separately from the area of work-in-progress, processed, cooked and packaged products.
The conditions of storage in terms of temperature and humidity requisite for enhancing the shelf life of the respective food materials / products shall be maintained. 5.2.5 Storage of raw materials, ingredients, work-in-progress and processed / cooked or packaged food products shall be subject to FIFO (First in, First Out), FEFO (First Expire First Out) stock rotation system as applicable. 5.2.6 Containers made of non-toxic materials shall be provided for storage of raw materials, work-in-progress and finished / ready to serve products.
The food materials shall be stored on racks / pallets such that they are reasonably well above the floor level and away from the wall so as to facilitate effective cleaning and prevent harbouring of any pests, insects or rodents. 5.3 Food Processing / Preparation, Packaging and Distribution / Service 5.3.1.Time and temperature control 5.3.1.1 The Food Business shall develop and maintain the systems to ensure that time and temperature are controlled effectively where it is critical to the safety and suitability of food.
</passage>
```

## 25. lic-street-vendors (answerable)

**Question:** Does a street food vendor registered under the Street Vendors Act also need a separate FSSAI registration?

**Reference:** No. Since March 2026, street food vendors, hawkers, food trucks and carts registered under the Street Vendors (Protection of Livelihood and Regulation of Street Vending) Act, 2014 are deemed registered under the FSS Act. They must still meet the hygiene and sanitary requirements of Schedule 4.

**Answer:**

1. Street food vendors, hawkers, food trucks, carts and any such other food businesses registered under the Street Vendors (Protection of Livelihood and Regulation of Street Vending) Act, 2014 (7 of 2014) shall be deemed registered under the Food Safety and Standards Act,2006 (34 of 2006). *(cites 1)*
2. Provided that the food business operators, including those exempted shall comply with hygiene and sanitary requirements specified in Schedule 4. *(cites 1)*
3. The Food Authority may specify any condition or procedure in this regard for the purpose of this clause. *(cites 1)*
4. The Food Authority may specify turnover threshold or any other classification criteria and registering authority for granting registration for various food business from time to time. *(cites 1)*

```
<passage n="1">
Document: licensing-amd-4, page 4
Clause: 3
3. In the said regulations, in regulation 2.1,-
(a) in sub-regulation 2.1.1,-
(i) in clause (4), after the proviso, the following proviso shall be inserted, namely:- “Provided further that the Food Authority may grant registration certificate instantly on submission of requisite documents and the Food Authority may specify any condition or procedure in this regard.”;
(ii) after clause (6), the following shall be substituted, namely:- “(7) Street food vendors, hawkers, food trucks, carts and any such other food businesses registered under the Street Vendors (Protection of Livelihood and Regulation of Street Vending) Act, 2014 (7 of 2014) shall be deemed registered under the Food Safety and Standards Act,2006 (34 of 2006): Provided that the food business operators, including those exempted shall comply with hygiene and sanitary requirements specified in Schedule 4: Provided further that the Food Authority may specify any condition or procedure in this regard for the purpose of this clause; (8) The Food Authority may specify turnover threshold or any other classification criteria and registering authority for granting registration for various food business from time to time.”;
(b) in sub-regulation 2.1.2, after clause (5), the following clause shall be inserted, namely:- “(6) The Food Authority may specify the eligibility criteria or conditions for commencing or carrying on food businesses and Licensing Authority for various food business from time to time.” ;
</passage>
```

```
<passage n="2">
Document: licensing-2011, page 8-9
Clause: Form A - Form A
Form ‘A’
Application for Registration / Renewal of Registration under Food Safety and Standards Act, 2006 Kind of business:  Permanent/Temporary Stall holder  Hawker (Itinerant / Mobile food vendor))  Home based canteens/dabba wallas  Petty Retailer of snacks/tea shops  Manufacturer/Processor Photograph of the Applicant  Re Packer  Food stalls/arrangements in Religious gatherings, fairs etc  Milk producers (who are not member of dairy co operative society)/ milk vendor  Dhaba  Fish/meat/poultry shop/seller  Other(s), please specify:________
(a) Name of the Applicant/Company: _______________________________________________________________
(b) Designation  Individual  Partner  Proprietor  Secretary of dairy co-operative society.  Others (Please specify)
(c) Proof of Identity of applicant: __________________________________________________________________ [Note: Please submit a copy of photo ID like Driving License, Passport, Ration Card or Election ID card]
(d) Correspondence address: _____________________________________________________________________ _________________________________________________________________________________________ Tel No:____________Mobile No.:____________ Fax No.:___________Email:________________________ [Note: In case the number(s) are a PP or common number(s), please specify the name of the contact person as well]
(e) Area or Location where food business is to be conducted/Address of the premises: ______________________ _________________________________________________________________________________________
(f) Description of the food items proposed to be Manufactured or sold: S.No. Name of Food category Quantity in Kg per day or M.T. per annum Please attach separate sheet if required
(g) Total Annual turnover from the food business, if existing, alongwith any supporting document(s) showing proof of income (*In case of renewal): __________________________________________________________________ _________________________________________________________________________________________
(h) In case of new business - intended date of start: ___________________________________________________
(i) In case of seasonal business, state the opening and closing period of the year:_______
(j) Source of water supply: Public supply Private supply Any other source
(k) Whether any electric power is used in manufacture of the food items:  Yes  No If yes, please state the exact HP used or sanctioned Electricity load: ___________________________________
</passage>
```

```
<passage n="3">
Document: labelling-2020, page 35
Clause: 5 - Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
(7)FSSAI logo and license number.-
(a) The FSSAI logo and license number under the Act shall be displayed on the label of the food package in contrast color to the background as below: Lic. No. XXXXXXXXXXXXXX
(b) The FSSAI logo and license number of the brand owner shall be displayed on the label. In addition, the license number of the manufacturer or marketer or packer or bottler, as the case may be, if different from the brand owner, shall also be displayed on the label.
(c) In case of imported food products, the importer shall display FSSAI logo and license number along with name and address of importer.
(d) Every food business operator shall display on all its premises, where food is stored, processed, distributed or sold, the Registration/Licence No. as the case may be or Food Safety Display Board if specified, along with other information as may be specified by the Food Authority from time to timeat a prominent place in the premises.
(e) Fortified food and organic food shall be marked with the logo as specified in schedule II of these regulations. FSSAI may specify logo for any other food as decided from time to time.
(8) Net quantity, Retail Sale Price and Consumer Care details.- Declaration and manner of declarationof Net quantity, Retail Sale Price and Consumer Care details shall be as provided in Legal Metrology Act, 2009 (1 of 2010) and the Rules made there under.
(9) Lot/Code/Batch identification.- A batch number or code number or lot number shall be declared on the label.
</passage>
```

## 26. org-small-producer (answerable)

**Question:** Does a small farmer selling organic produce directly to customers need organic certification?

**Reference:** No. Organic food marketed through direct sales by a small original producer or producer organisation (as the Food Authority determines) to the end consumer is exempt from the certification systems. Aggregators who sell such food directly to consumers are exempt too.

**Answer:**

1. No, small farmers selling organic produce directly to customers are exempted from the provisions of the systems referred in sub-regulation (1) of the Compendium of Organic Foods Regulations, 2017. *(cites 2)*
2. They are exempted from the provisions of the systems referred in sub-regulation (1) and they shall maintain records of traceability and comply with any of the provisions of the systems mentioned in sub-regulation (1). *(cites 1)*
3. However, they must comply with the requirements laid down under these regulations, including displaying organic food in a manner distinguishable from non-organic food. *(cites 3)*
4. Additionally, they must ensure that the organic food is manufactured, packed, sold, offered for sale, marketed, or otherwise distributed or imported in accordance with the requirements laid down under these regulations. *(cites 2)*
5. The small farmer must also display the organic food in a manner distinguishable from the display of non-organic food. *(cites 3)*

```
<passage n="1">
Document: organic-compendium, page 2
Clause: 4 - Chapter II: Organic Food Labelling and Certification > Applicability of the systems
4. Applicability of the systems. - (1) The organic food offered or promoted for sale shall also comply with all the applicable provisions of one of the following systems, namely: -
(i) National Programme for Organic Production (NPOP);
(ii) Participatory Guarantee System for India (PGS-India).
(iii) Any other system or standards as may be notified by the Food Authority from time to time.
(2) The Organic food which is marketed through direct sales by the small original producer or producer organisation, as determined by the Food Authority from time to time, to the end consumer shall be exempted from the provisions of the systems referred in sub-regulation (1).
1[(3) Aggregators or Intermediaries who collect organic food from small original producer or producer organization and sell it to the end consumer directly, are exempted from the provisions of the systems referred in sub-regulation (1) and they shall maintain records of traceability and comply with any of the provisions of the systems mentioned in sub-regulation (1) and organic food shall not carry Food Safety and Standard Authority of India's organic logo.]
</passage>
```

```
<passage n="2">
Document: organic-compendium, page 2
Clause: 2(2) - Chapter I: General > Definitions
(2) All other words and expressions used herein and not defined but defined in the Act or rules or regulations made there under shall have the meanings assigned to the same in the Act or rules or regulations respectively.
CHAPTER II Organic Food Labelling and Certification
3.Manufacture, pack, sell etc., of organic food. - No person shall manufacture, pack, sell, offer for sale, market or otherwise distribute or import any organic food unless they comply with the requirements laid down under these regulations.
</passage>
```

```
<passage n="3">
Document: organic-compendium, page 3
Clause: 8 - Chapter II: Organic Food Labelling and Certification > Display
8. Display.- The seller of organic food either exclusively or as part of his retail merchandise shall display such food in a manner distinguishable from the display of non-organic food.
CHAPTER III Imports and Reciprocity
9.Import of organic food. - (1) Organic food imports under bilateral or multilateral agreements on the basis of equivalence of standards between National Programme for Organic Production and the organic standards of the respective exporting countries shall not be required to be re- certified on import to India subject to their compliance with the provisions of the Act, the rules and regulation made there under. (2) The organic food consignments referred to in sub-regulation (1) shall be accompanied by a transaction certificate issued by an Accredited Certification Body covered under the terms of the equivalence agreement.
</passage>
```

## 27. pack-conformity-certificate (answerable)

**Question:** What certificate do I need from my pouch supplier to show the packaging is food grade?

**Reference:** Every food business operator must obtain a certificate of conformity, issued by a NABL accredited laboratory against the Packaging Regulations, for the packaging material (or the layers) that comes in contact with the food.

**Answer:**

1. A certificate of conformity to the Food Safety and Standards (Packaging) Regulations, 2018, is required. *(cites 1, 2)*
2. The certificate should be issued by a recognized testing laboratory or the manufacturer of the packaging material. *(cites 1, 2)*
3. The certificate should specify the type of packaging material, its composition, and the overall migration limit. *(cites 1, 2)*
4. The certificate should be issued for primary packaging only, where the food or ingredient comes in direct contact with the packaging material. *(cites 3)*

```
<passage n="1">
Document: packaging-2018, page 12
Clause: 2 - Definitions
2. Definitions.- (1) In these regulations unless the context otherwise requires:-
(a) “Act” means the Food Safety and Standards Act, 2006 (Act 34 of 2006);
(b) “food grade” means material made of substances which are safe and suitable for their intended use, and shall not endanger human health or result in unacceptable change in the composition of the food or organoleptic characteristics;
(c) “multilayer/composite food packaging” means a food packaging material composed of two or more layers of same or different types of packaging materials specified under these regulations;
(d) “overall migration limit” means the maximum permitted amount of non-volatile substances released from a material or article into food simulants;
(e) “package or container” means a pre-packaged box, bottle, casket, tin, barrel, case, pouch, receptacle, sack, bag, wrapper or such other things in which an article of food is packed;
(f) “packaging material” means materials such as cardboard, paper, glass, metal, plastic, multi-layer packaging material used for packaging of food products;
(g) “primary food packaging” means packaging material in direct contact with food products;
(h) “secondary food packaging” means packaging material which encloses the primary food packaging and does not come in direct contact with food products;
(i) “specific migration limit” means the maximum permitted amount of a given substance released from a material or article into food or food simulants.
(2) All other words and expressions used herein and not defined, but defined in the Act, rules or regulations made thereunder, shall have the meanings assigned to them in the Act, rules or regulations, respectively.
</passage>
```

```
<passage n="2">
Document: packaging-compendium, page 1-2
Clause: 2 - Definitions
2. Definitions. - (1) In these regulations unless the context otherwise requires: -
(a) “Act” means the Food Safety and Standards Act, 2006 (Act 34 of 2006);
(b) “food grade” means material made of substances which are safe and suitable for their intended use, and shall not endanger human health or result in unacceptable change in the composition of the food or organoleptic characteristics;
(c) “multilayer/composite food packaging” means a food packaging material composed of two or more layers of same or different types of packaging materials specified under these regulations;
(d) “overall migration limit” means the maximum permitted amount of non- volatile substances released from a material or article into food simulants;
(e) “package or container” means a pre-packaged box, bottle, casket, tin, barrel, case, pouch, receptacle, sack, bag, wrapper or such other things in which an article of food is packed;
(f) “packaging material” means materials such as cardboard, paper, glass, metal, plastic, multi-layer packaging material used for packaging of food products;
(g) “primary food packaging” means packaging material in direct contact with food products;
(h) “secondary food packaging” means packaging material which encloses the primary food packaging and does not come in direct contact with food products;
(i) “specific migration limit” means the maximum permitted amount of a given substance released from a material or article into food or food simulants.
(2) All other words and expressions used herein and not defined, but defined in the Act, rules or regulations made thereunder, shall have the meanings assigned to them in the Act, rules or regulations, respectively.
</passage>
```

```
<passage n="3">
Document: licensing-compendium, page 49
Clause: Schedule 4, 5.4.2 - Schedule 4 > Part II > Food Packaging > For primary packaging (i.e packaging in which the food or ingredient or
5.4.2 For primary packaging (i.e packaging in which the food or ingredient or additive comes in direct contact with the packaging material), only Food grade packaging materials are to be used . For packaging materials like aluminium plastic and tin, the standards to be followed are as mentioned under the FSS Regulations and rules framed there under.
</passage>
```

## 28. pack-recycled-pet (answerable)

**Question:** Is recycled PET allowed for food packaging?

**Reference:** Yes, since the 2025 amendment: products made of recycled PET may be used for packaging, storing, carrying or dispensing food as and when standards and guidelines are notified by the Food Authority, and must comply with the national standards for such materials. The 2018 text prohibited packaging made of recycled plastics.

**Answer:**

1. Yes, but only when standards and guidelines are notified by the Food Authority and such packaging materials comply with national standards or regulations as applicable to such materials. *(cites 1, 2)*
2. The maximum migration limits for substances from recycled PET packaging materials are specified in Table 1 of the Food Safety and Standards (Packaging) Regulations, 2018. *(cites 1)*
3. Recycled PET packaging materials must comply with the national standards or regulations as applicable to such materials. *(cites 1, 2)*
4. The use of recycled PET packaging materials for food packaging is subject to the notification of standards and guidelines by the Food Authority. *(cites 1, 2)*
5. The Food Safety and Standards (Packaging) Regulations, 2018 specify the maximum migration limits for substances from recycled PET packaging materials. *(cites 3)*

```
<passage n="1">
Document: packaging-compendium, page 5
Clause: 4(4)(e) - Specific Requirements for Primary food packaging
3[(e) Products made of recycled polyethylene terephthalate (PET) may be used for packaging, storing, carrying or dispensing of food products as and when standards and guidelines are notified by the Food Authority and such packaging materials shall comply with national standards or regulations as applicable to such materials.] Table 1 Requirement for specific migration limits of substances from plastic materials intended to be in contact with articles of food
| SI. No. | Substances | Maximum Migration Limit (mg/Kg) |
|---|---|---|
| 1. | Barium | 1.0 |
| 2. | Cobalt | 0.05 |
| 3. | Copper | 5.0 |
| 4. | Iron | 48.0 |
| 5. | Lithium | 0.6 |
| 6. | Manganese | 0.6 |
| 7. | Zinc | 25.0 |
| 2[8. | Antimony | 0.04 |
</passage>
```

```
<passage n="2">
Document: packaging-amd-3, page 2
Clause: 2
2. In the Food Safety and Standards (Packaging) Regulations, 2018, in regulation 4, in sub-regulation (4), for clause (e), the following clause shall be substituted, namely: – ‘(e) Products made of recycled polyethylene terephthalate (PET) may be used for packaging, storing, carrying or dispensing of food products as and when standards and guidelines are notified by the Food Authority and such packaging materials shall comply with national standards or regulations as applicable to such materials.’ G. KAMALA VARDHANA RAO, Chief Executive Officer [ADVT.-III/4/Exty./1124/2024-25]
</passage>
```

```
<passage n="3">
Document: packaging-2018, page 14-15
Clause: 4(4)(e) - Specific Requirements for Primary food packaging
(e) Products made of recycled plastics including carry bags shall not be used for packaging, storing, carrying or dispensing articles of food. Table 1 Requirement for specific migration limits of substances from plastic materials intended to be in contact with articles of food
| SI. No. | Substances | Maximum Migration Limit (mg/Kg) |
|---|---|---|
| 1. | Barium | 1.0 |
| 2. | Cobalt | 0.05 |
| 3. | Copper | 5.0 |
| 4. | Iron | 48.0 |
| 5. | Lithium | 0.6 |
| 6. | Manganese | 0.6 |
| 7. | Zinc | 25.0 |
</passage>
```

## 29. unans-claim-fee-amount (unanswerable)

**Question:** How much is the fee to apply for approval of a new health claim?

**Reference:** The documents do not answer this. (The claims regulations say the application goes with fees "as prescribed by FSSAI" and that fees aren't refunded, but they don't state the amount.)

**Answer:**

1. The food business operator shall submit an application along with applicable fees as prescribed by Food Safety and Standards Authority of India. *(cites 1, 2)*
2. The fees paid by the applicant for recognition shall not be refunded under any circumstances. *(cites 1, 2)*
3. The fees prescribed by Food Safety and Standards Authority of India are not specified in the passages. *(cites 1, 2, 3)*

```
<passage n="1">
Document: claims-compendium, page 6-7
Clause: 12 - Procedure for approval of claims
12. Procedure for approval of claims.- (1) The food business operator shall submit an application along with applicable fees as prescribed by Food Safety and Standards Authority of India consisting of the following information, namely:-
(i) Claim to be made;
(ii) Name of ingredient, nutrient or substance on the basis of which the claim is to be made;
(iii) Validated Method of analysis of ingredient or substance for which the claim is to be made;
(vi) Scientific information or materials substantiating the claim; (v) How is the claim clear and meaningful and help consumers to comprehend the information provided; (vi) Well-designed human intervention studies in case of health claims conducted by or under guidance of established research institutions; and
(vii) Any other useful information.
(2) The food authority itself or may appoint an agency or panel to carry out preliminary scrutiny of the application submitted by food business operators or marketers for approval of their claims.
(3) On scrutiny, deficiencies, if any, shall be informed to applicant within ninety days from the date of receipt of application and the applicant shall provide the information required by the food authority within thirty days of the receipt of the communication, failing which the application shall be rejected without any further reference.
(4) The fees paid by the applicant for recognition shall not be refunded under any circumstances.
(5) After scrutiny, the Food Authority may pass a speaking order either for approval or rejection of concerned claims and may also suggest an amendment for the concerned claim.
(6) The amended claim referred to in sub-regulations (5) may be submitted to the Food Authority within thirty days for reconsideration.
</passage>
```

```
<passage n="2">
Document: claims-2018, page 26
Clause: 12 - Procedure for approval of claims
12. Procedure for approval of claims.- (1) The food business operator shall submit an application along with applicable fees as prescribed by Food Safety and Standards Authority of India consisting of the following information, namely:-
(i) Claim to be made;
(ii) Name of ingredient, nutrient or substance on the basis of which the claim is to be made;
(iii) Validated Method of analysis of ingredient or substance for which the claim is to be made;
(vi) Scientific information or materials substantiating the claim; (v) How is the claim clear and meaningful and help consumers to comprehend the information provided; (vi) Well-designed human intervention studies in case of health claims conducted by or under guidance of established research institutions; and
(vii) Any other useful information.
(2) The food authority itself or may appoint an agency or panel to carry out preliminary scrutiny of the application submitted by food business operators or marketers for approval of their claims.
(3) On scrutiny, deficiencies, if any, shall be informed to applicant within ninety days from the date of receipt of application and the applicant shall provide the information required by the food authority within thirty days of the receipt of the communication, failing which the application shall be rejected without any further reference.
(4) The fees paid by the applicant for recognition shall not be refunded under any circumstances.
(5) After scrutiny, the Food Authority may pass a speaking order either for approval or rejection of concerned claims and may also suggest an amendment for the concerned claim.
(6) The amended claim referred to in sub-regulations (5) may be submitted to the Food Authority within thirty days for reconsideration.
</passage>
```

```
<passage n="3">
Document: claims-2018, page 1
Press Release Food Safety and Standards (Advertising and Claims) Regulations, 2018 Food Safety and Standards Authority of India (FSSAI) has finalised the regulations pertaining to claims and advertisements by food business operators in respect of their food products.
These regulations are aimed at establishing fairness in claims and advertisements of food products and make food businesses accountable for such claims /advertisements so as to protect consumer interests.
Many claims, listed in various schedules of these regulations with related criteria, are permitted to be made by food business operators without the need for seeking prior approval from the food regulator.
However, other types of claims not standardised under these regulations may require approval from the Food Authority and should be supported with sound scientific basis.
With a detailed procedure for approval of claims included in these regulations, food businesses may seek prior approval from FSSAI for reduction of disease risk claims other than those specified in these regulations.
These regulations contain several sections detailing definitions; general principles for claims and advertisements; criteria for nutrition claims (including nutrient content or nutrient comparative claims), non-addition claims (including non-addition of sugars and sodium salts), health claims (reduction of disease risk), claims related to dietary guidelines or healthy diets, and conditional claims; claims that are specifically prohibited; and procedures for approval of claims and redressal of non-compliances under these regulations.
As per these regulations, food business cannot use the words/phrases such as natural, fresh, original, traditional, authentic, genuine, real etc. on the food labels except under specific conditions detailed therein.
Such restrictions are primarily aimed at restricting an open-ended use of these words/phrases by food businesses on frivolous grounds.
</passage>
```

## 30. vegan-logo-amendment (answerable)

**Question:** When does the new vegan logo specification come into force?

**Reference:** On 1 July 2027. The amendment notified on 21 May 2026 substitutes regulation 4(2): every package of vegan food, after approval, must carry the logo as specified in it.

**Answer:**

1. The new vegan logo specification does not come into force. *(cites 2, 3)*
2. The logo specifications are approved after 1st July, 2027. *(cites 2, 3)*
3. The logo specifications are specified in the Food Safety and Standards (Vegan Foods) Regulations, 2022, which come into force on 1st July, 2027. *(cites 2, 3)*
4. The logo specifications are specified in the Food Safety and Standards (Vegan Foods) Regulations, 2022, which are amended by the Food Safety and Standards (Vegan Foods) Amendment Regulations, 2026. *(cites 2, 3)*
5. The amendment comes into force on 1st July, 2027. *(cites 2)*

```
<passage n="1">
Document: nutra-compendium, page 18
Clause: 8(3)(iii) - Food for special dietary use, other than infants, and those products
(iii) Every package containing food for special dietary use shall carry the following information on the label, namely:-
(a) the words “FOOD FOR SPECIAL DIETARY USE” followed by “Food for……...” (mentioning the particular physiological or health condition)”;
(b) a statement “For weight control and management" in close proximity to the name of the articles of food specially prepared for weight management and control; Amendment for insertion of new provision 1[(ba) a statement “FOR SPORTSPERSON ONLY" in close proximity to the name of the articles of food, “Recommended to be used under medical advice by a physician or certified dietician ornutritionist only” and the logo as specified below for the article of food specially prepared for sportsperson. ] [Amendment in force from 6th September, 2021; FBOs to comply with the provisions by 1st April, 2022]
(c) a statement that the product is not to be used by pregnant, nursing and lactating women or by infants, children, adolescents and elderly, except when medically advised; Amendment for substitution of highlighted provision 1[(c) a statement that the product is not to be used by pregnant, nursing and lactating women or by infants, children under 5 years, adolescents and elderly except when medically advised: Provided that in case of the article of food specially prepared for sportsperson, a statement that the product is not to be used by pregnant, nursing and lactating women or by infants, children under 5 years and elderly.] [Amendment in force from 6th September, 2021; FBOs to comply with the provisions by 1st April, 2022]
(d) a statement on the target consumer group, rationale for use of the product and a description of the properties or characteristics that make it useful;
</passage>
```

```
<passage n="2">
Document: vegan-amd-1, page 3
Clause: 1
1.
(1) These regulations may be called the Food Safety and Standards (Vegan Foods) Amendment Regulations, 2026.
(2) They shall come into force on 1st July, 2027.
</passage>
```

```
<passage n="3">
Document: vegan-amd-1, page 3-4
Clause: 2
2. In the Food Safety and Standards (Vegan Foods) Regulations, 2022, in regulation 4, for sub-regulation (2), the following shall be substituted, namely:- “(2) Every package of vegan foods, after the approval, shall carry the logo as specified below:
Specifications of Logo:
|  | A | B | C | D | E | F | G | H | I |
|---|---|---|---|---|---|---|---|---|---|
| Milimetre (mm) | 7 | 10 | 7 | 2 | 3.25 | 3.3 | 1 | 15 | 15 .”. |
RAJIT PUNHANI, Chief Executive Officer [ADVT.-III/4/Exty./106/2026-27]
</passage>
```


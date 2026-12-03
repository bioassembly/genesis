# Source and citation policy v0.7.0

No invented citations. Every factual claim falls in one tier:

1. **Verified**: checked against primary source on stated date. Format:
   `JASPAR:MA0108 (TBP, verified 2026-09-06)`, `SO:0000174 (Ontobee, verified 2026-09-06)`.
   Verified 2026-09-06: MA0108=TBP, MA0139=CTCF, MA0150=NFE2L2, MA0259=ARNT::HIF1A,
   MA0114=HNF4A (not generic HRE), MA0771=HSF4 (not HSF1), SO:0000174=TATA_box,
   SO:0000057=operator.
2. **Needs verification**: everything else. Mark `needs_verification: true`,
   database string `X:needs verification`, empty fields over guesses.
3. **Corrections log**: MA0114 record renamed to HNF4A-bound element (was generic HRE);
   HSE corrected to HSF family (was HSF1-specific). See CHANGELOG 0.7.0.

Preferred sources: Sequence Ontology (Ontobee/OLS), JASPAR API, GENCODE, ENCODE,
RefSeq, Rfam, Dfam, ClinVar. iGEM/Addgene pages need verification (no stable API).
Dfam API endpoint unconfirmed: do not assert DF IDs without checking.

## v0.9.0 verification sweep (2026-09-06, researcher lanes + spot API checks)

- JASPAR API: MA0108=TBP, MA0139=CTCF, MA0150=NFE2L2, MA0259=ARNT::HIF1A,
  MA0114=HNF4A (corrected), MA0771=HSF4 (corrected). Ontobee SO: SO:0000174, SO:0000057.
- Structure: Cockerill/Garrard + Mirkovitch 1984 (MAR); Wang 1979 + Rich/Zhang 2003 (Z-DNA);
  Lilley 1980 + Wells 1988 (cruciform); Thomas 1976 + Aguilera/Garcia-Muse 2012 (R-loop).
- Organelle transfer: Lopez 1994 + Hazkani-Covo 2010 (NUMT); Timmis 2004 + Kleine 2009 (NUPT).
- Evolution: Pollard 2006 + Prabhakar 2006 (HAR); Sabeti 2002 + Voight 2006 (sweeps).
- Repair/timing: Knipscheer 2009 + Ceccaldi 2016 (ICL); Hiratani 2009 + Pope 2014 (TTR).
- 3D genome: Kueng 2006 + Gandhi 2006 (WAPL); Fudenberg 2016 + Vian 2018 (stripes);
  Lieberman-Aiden 2009 + Dixon 2015 (compartments).
- Regulation: Tokusumi 2007 + Haberle/Stark 2018 (XCPE1); Heinz 2015 + Ostuni 2013
  (signal enhancers); Moorman 2006 + Whyte 2013 (TF clusters).
- Relics/variation: Zhang 2003 + Fink 1987; Villar 2015 + Cotney 2013; Sharp 1981 +
  Sorek 2007; Balakirev/Ayala 2003 + 1000 Genomes 2015.
- Lane-cited reviews (accepted as tier-2, single-source where noted in record):
  Brennecke 2007, Carthew/Sontheimer 2009, Jeck 2013, Mandal/Breaker 2004,
  Grundy/Henkin 1993, Kim 2010, Core 2008, Preker 2008, Hinnebusch 2014,
  Chaney/Clark 2015, Presnyak 2015, Cech 1990, Lambowitz/Zimmerly 2011,
  Wahl 2009, Roca 2013, Dhir/Buratti 2006, Wong 2016, Kurosaki/Maquat 2016,
  Kutach/Kadonaga 2000, Hernandez 2001, Duff 2015, Irimia 2014,
  Miller/White 2006, Marzluff 2008, Proudfoot 2011, Berry 1991,
  Jacks/Varmus 1985, Dunn 2013, Kozak 1999, Ingolia 2011.
## v0.10.0 Europe PMC rigor pass (2026-09-06, 5 citation lanes, ~95 citation parts)

- VERIFIED with PMID (~70): full list in records; e.g. MAR PMID:3002631/6091913;
  Z-DNA PMID:514347/12838348; R-loop PMID:781674/22541554; NUPT PMID:14735123/19014347;
  HAR PMID:16915236; sweeps PMID:12397357/16494531; ICL PMID:19965384; TTR PMID:19345088;
  WAPL PMID:17113138/17112726; stripes PMID:27210764/29706548; compartments PMID:19815776/25693564;
  XCPE1 PMID:17210644; pausing PMID:22986266; CAGE PMID:16645617; piRNA PMID:17346786/30446728;
  circRNA PMID:23249747; riboswitch PMID:15173824; T-box PMID:8348614; eRNA PMID:20393465/24670763;
  divergent PMID:19056941; PROMPT PMID:19056938; IRE PMID:3685996; SECIS PMID:1825132;
  frameshift PMID:2416054; spliceosome PMID:19239890; microexon PMID:25525873; NMD PMID:26787741.
- WRONG journal corrected (13): Lilley 1980 PNAS (not Nature); Wells→FASEB J 1988 (not JBC);
  Lopez 1994 J Mol Evol (not Nature); Hazkani-Covo 2010 PLoS Genet (not TiG);
  Ceccaldi 2016 Nat Rev Mol Cell Biol (not Nat Rev Cancer); Pope 2014 Nature (not Genome Res);
  Hentze 1987 Science (not Cell); Proudfoot 2011 Genes Dev (not Cell);
  Lambowitz 2011 CSH Perspect (not Annu Rev); Dhir 2010 FEBS J (not 2006);
  Kurosaki 2016 J Cell Sci (not Nat Rev); Cotney 2013 Cell (not PLoS Genet);
  Sorek 2007 RNA (not Genome Res); Zhang 2003 reattributed to Balakirev/Ayala.
- NOT_FOUND, stamp removed (8): Prabhakar 2006 (dropped from HAR record);
  Hinnebusch 2014, Presnyak 2015, Cech 1990, Roca 2013, Wong 2016, Hernandez 2001,
  Kutach 2000: claim text kept, marked `citation needs verification`.
- Rules: `basis_refs` (PMID) added to CHROM.01, 3D.01, SPLICE.01. Journal-only
  corrections did not change rule formulas.
- Remaining flagged (by design): L3 prediction-only, L4 weak, L5 disputed
  (phase-separation, mt-G4, TAD-necessity, dual-coding), L6 orphans/dark-matter
  (0386-0390, 0470) and simulation-only parts (0375).

## v0.11.0 verification sweep (2026-09-06/07, Europe PMC)
- PMID-verified, nv cleared (27): MAR/SAR 3002631+6091913; Z-DNA 514347+12838348;
  cruciform 6256738+3053307; R-loop 781674+22541554; XCPE1 17210644+29946135;
  signal enhancer 25650801+23332752; TF cluster 16880385+23582322; HAR 16915236;
  sweeps 12397357+16494531; promoter relic 14616058; enhancer relic 25635462+23827682;
  splice relic 7226224+17709368; polymorphic pseudogene 14616058; NUMT 7932781+20168995;
  NUPT 14735123+19014347; TTR 19345088+25409831; ICL 19965384+27145721;
  WAPL 17113138+17112726; stripes 27210764+29706548; compartments 19815776+25693564;
  kill switch 25607366; stretch enhancer 24127591; pioneer 22056668; looping 11847345;
  retrotransposon fragment + Tc1-mariner/hAT/MULE ends 26045719; stage enhancer (HAR) 16915236;
  PYLIS 16164991; intronic splicing 12626338.
- Journal errors corrected: Parker 2013 PNAS (not Nature); Bao 2015 Mob DNA (not NAR);
  Theobald-Dietrich 2005 Biochimie (not NAR, pyrrolysine not selenocysteine);
  Hinnebusch 2014 Annu Rev Biochem (not Annu Rev Genet); Smith 2012 MMBR (not ARG);
  Peters 2008 Genes Dev (not Cell); Spiro 1990 FEMS Microbiol Rev (not Mol Microbiol);
  Wicke 2011 Plant Mol Biol (not New Phytol); Partridge 2009 FEMS Microbiol Rev (not CMR);
  Lawrence operon paper Genetics 1996 (not Nat Rev Genet).
- Misattributions fixed: Vika/vox Landy 1989 -> Karimova 2013 PMID:23143104;
  Dre-rox Sauer 1998 -> Sauer & McDermott 2004 PMID:15550568;
  RMCE/HDR Landy 1989 -> Jasin & Rothstein 2013 PMID:24097900;
  McDaniell allele-specific PMID 20299552 -> 20299549.
- New PMID citations (all Europe PMC-verified): Black 12626338; Dunn 24302569;
  Kutach 10848601; Cech 2197983; Presnyak 25768907; Rao 25497547; Guelen 18463634;
  Bernstein 16630819; Sandoval 21593595; Tukiainen 29022598; Thanos 8548797;
  Weirauch 25215497; HapMap 16255080; Broach 6286142; Sternberg 6276557;
  Schatz 21854230; Chaudhuri 15229473; Golic 2509077; Branda 14723844;
  Friedrich 1653172; Gibson 19363495+18218864; Lutz 9092630; Motta-Mena 24413462;
  Kortmann 22421878; Spiro 2248796; Wozniak 20601965; Smith 22688812;
  Ellegren 15153996; Marshall 18252209; Gottschling 2225075; Peters 19056890;
  Jacob 13718526; Battesti 21639793; Salgado 23203884; Partridge 19416365;
  Lawrence 8844169; Grindley 16756503; Walker 17240289; Butler 16566758;
  Gehring 8389423; Barlow 24492710; Mouse Consortium 12466850; Iafrate 15286789;
  Duret 19630562; Livny 17905987; Nordstrom 2694936; Zoschke 29610211;
  Wicke 21424877; Ivics 9390559; Blackburn 642006; Levine 12853946;
  ENCODE 22955616; Thurman 22955617; antiSMASH 21672958; Nobrega 14563999;
  McDaniell 20299549; Lambowitz 20463000.
- NOT_FOUND / demoted (false stamps removed, claim kept): Knight 2003 BioBrick
  (grey literature, no PMID); Mannan Biosensors review; van Koningsbruggen 2010 NAD;
  Fraser 1996 Virology piggyBac; Bessereau 2001 Mos1; Bouhassira 1997 RMCE;
  NIPBL loader primary; textbook/protocol refs (Sambrook, Miller, Lewin, Mobile DNA III,
  Principles of Virology, Illumina Guide, EcoCyc, mtDNA/AAV2/plastome annotations,
  NIST STRBase docs, GeneReviews, GENCODE, ENCODE-compendium shorthand).
- Fixed in v0.41.0: name/definition rotation in GENELEM:0305-0315 block
  repaired (definitions moved to their topic records, displaced variants
  preserved in notes, emptied records flagged needs verification).

## v0.82.0 Sequence Ontology and external mapping audit (2026-11-29)

- **Scope and distinction:** All 60 distinct Sequence Ontology (SO) identifiers across `data/elements.json` and `data/taxonomy.json` were checked against the European Bioinformatics Institute (EBI) Ontology Lookup Service (OLS4) API (`https://www.ebi.ac.uk/ols4/api/ontologies/so/terms/...`) for active status, official label, and semantic fit to each record's definition. External identifier and bibliographic metadata checks verify that an accession resolves to the intended concept or paper; they do not substitute for independent expert validation of the underlying biological claim.
- **Taxonomy domain fix:** Removed `SO:0000804` (`engineered_region`) from domain `C` (`transcription_related_elements`) in `data/taxonomy.json`. Retained active domain-level SO anchors on domains `A` (`SO:0000704` `gene`), `F` (`SO:0000655` `ncRNA`), `K` (`SO:0001037` `mobile_genetic_element`), and `P` (`SO:0000336` `pseudogene`).
- **Record-level SO audit (208 non-flagged records audited):**
  - Kept unchanged: `38` records with verified active, semantically matching SO terms.
  - Corrected or refined: `86` records updated to verified active OLS4 terms, including obsolete IDs (`SO:0000009` -> `SO:0002027` `uORF`, `SO:0000045` -> `SO:0001759` `unitary_pseudogene`, `SO:0000168` -> `SO:0002058` `exonic_splicing_silencer`, `SO:0000649` -> `SO:0000643` `minisatellite`) and semantic misassignments (`SO:0000135` `maternally_imprinted` on Shine-Dalgarno/Kozak/RBS -> `SO:0000552`/`SO:0001647`/`SO:0000139`; `SO:0000208` `terminal_inverted_repeat_element` on LINE-1/CpG island/ICR/CTCF/TAD boundary/G4 -> `SO:0002272`/`SO:0000307`/`SO:0002191`/`SO:0001974`/`SO:0002305`/`SO:0000003`; `SO:0000430` `R_three_prime_LTR_region` on loxP/FRT/RSS/S-region/homing endonuclease/cer -> `SO:0000342`/`SO:0001532`/`SO:0001836`/`SO:0001257`; `SO:0000206` `SINE_element` on LTR retrotransposon/solo LTR/lentiviral LTR/PBS/prophage -> `SO:0000186`/`SO:0001003`/`SO:0000286`/`SO:0005850`/`SO:0001006`; `SO:0000804` `engineered_region` on natural promoters -> `SO:0000167`/`SO:0000613`; core promoter elements BREu/BREd/Inr/DPE/MTE -> `SO:0000016`/`SO:0001663`/`SO:0000014`/`SO:0000015`/`SO:0001162`; splicing sites branch point/PPT/ESE/ISE-ISS -> `SO:0000611`/`SO:0000612`/`SO:0000683`/`SO:0000320`+`SO:0002056`; centromeres `SO:0000577`; subtelomere `SO:0001997`; silencer `SO:0000625`; satellite DNA `SO:0000005`; SINE `SO:0000206`; oriT `SO:0000724`; integron attI/attC `SO:0000367`+`SO:0000950`; genomic island `SO:0000772`; response elements `SO:0002205`).
  - Removed (`[]`): `84` records where the prior SO term was obsolete, wrong, or over-broad and no unambiguous verified SO term fits (e.g., sequence contexts, synthetic circuits, peptide tags, disputed loci).
  - Post-audit state: `124` records mapped to `96` verified non-obsolete SO terms (including `GENELEM:0089` ultraconserved elements mapped to `SO:0000330` `conserved_region`, since UCEs span both coding and non-coding sequences).
- **External database audit:** Verified `Dfam:DF000000002` (`AluY` subfamily) via `https://dfam.org/api/families/DF000000002` on `GENELEM:0064` (replacing HTTP 404 accession `DF0000002`). Cleared `437` `"needs verification"` placeholder strings from `databases` so uncurated mappings remain empty `{}` (`13` records retain curated database entries: 6 verified JASPAR matrices, 1 verified Dfam family, and 6 iGEM part identifiers).
- **Citation consistency gate:** Updated `scripts/catalog.py` and `scripts/validate.py` so records lacking a dated citation check (`verified YYYY-MM-DD`) must carry `needs_verification: true`. Flagged `69` previously unmarked non-flagged `L1`/`L2` records (`294/467` records now carry `needs_verification: true`, including the `17` safety-flagged annotation-only entries).

## v0.83.0 Foundational pilot verification sweep (2026-11-29)

- **Scope and honesty boundary:** Curated 31 diverse non-sensitive pilot records against live Europe PMC, EBI OLS4, JASPAR REST API (`https://jaspar.elixir.no/api/v1/matrix/<id>/versions/`), and Dfam API (`https://dfam.org/api/families/DF000000002`). All 31 pilot records carry `claim_assessment: "ai_assisted"`, `expert_review: "none"`, explicit `source_access` (`abstract_only` or `metadata_only`), and conservative `needs_verification: true` pending human review.
- **Newly live-verified primary and review PMIDs (Europe PMC, 2026-11-29):**
  - Core and inducible motifs: `PMID:8643494` (Nikolov et al. 1996, TBP/TATA cocrystal), `PMID:12651739` (Smale and Kadonaga 2003, Pol II core promoter review), `PMID:6791577` (Breathnach and Chambon 1981, metadata only), `PMID:1646813` (Rushmore et al. 1991, ARE), `PMID:1448077` (Semenza and Wang 1992, HRE), `PMID:4587255` (Gilbert and Maxam 1973, lac operator).
  - Splicing, CRISPR, replication, telomeres, recombination, mobile elements, and chromatin: `PMID:2628164` (Reed 1989, 3' splice site), `PMID:17379808` (Barrangou et al. 2007, CRISPR adaptive resistance), `PMID:18703739` (Brouns et al. 2008, crRNA guidance), `PMID:2835363` (Sekimizu, Bramhill, and Kornberg 1988, oriC initiation), `PMID:3907856` (Greider and Blackburn 1985, telomerase), `PMID:22204421` (Deininger 2011, Alu review), `PMID:12213770` (Roy-Engel et al. 2002, Alu A-tails), `PMID:6954485` (Hoess, Ziese, and Sternberg 1982, loxP sequence), `PMID:2423876` (Bird 1986, CpG islands), `PMID:28985562` (Rao et al. 2017, cohesin depletion and loop domains), `PMID:23378589` (Jackson 2013, cellular IRES caveats).
  - Candidate and disputed records: `PMID:24830394` (Giambartolomei et al. 2014, GWAS-eQTL colocalization), `PMID:32913098` (GTEx Consortium 2020), `PMID:27618450` (Hansel-Hertsch et al. 2016, chromatin G4), `PMID:27708011` (Guo and Bartel 2016, in-vivo RNA G4 unfolding).
- **Live JASPAR and Dfam corrections:** Upgraded JASPAR accessions to versioned latest matrices (`MA0108.3` TBP, `MA0150.3` Nfe2l2, `MA0259.2` ARNT::HIF1A, `MA0139.2` CTCF), corrected `GENELEM:0016` (HSE) from `MA0771` (HSF4) to `MA0486.2` (HSF1), dropped unverified `GENCODE:promoter` (`0001`) and `iGEM:BBa_B0034 context` (`0027`), and recorded `iGEM:BBa_J23119` (`0111`) honestly as unverified (`xref_mapping: "partial"`) because iGEM lacks a verified automated API check.
- **Incomplete and conservative outcomes:** Retained `GENELEM:0119` (review-only citation), `GENELEM:0386` (orphan DHS), and `GENELEM:0389` (conflicting annotation locus; `record_kind: "unclassified"`, `citation_metadata: "unchecked"`) at `L6`, retained `GENELEM:0382` at `L4` and `GENELEM:0385` at `L5`, promoted 8 well-documented `L6` records conservatively (`6` to `L2`, `2` to `L3`), and downgraded 12 single-study `L1` records conservatively to `L2` so assigned tiers match cited literature.

## v0.83.0 Pilot mechanism repair and L5 disputed cohort sweep (2026-12-03)

- **Pilot mechanism completion (9 records):** Re-checked Europe PMC abstracts for the 9 foundational pilot records with empty `mechanism` fields (`GENELEM:0008`, `0023`, `0028`, `0029`, `0032`, `0064`, `0085`, `0111`, `0119`) and populated concise source-backed mechanisms consistent with their verified citations (`PMID:6277502`, `7568019`, `6694911`, `6387704`, `2839775`, `23378589`, `6281889`, `22204421`, `12213770`, `22495300`, `28985562`, `19298678`, `23026637`), retaining `GENELEM:0119` at `L6` because only a review is cited.
- **L5 disputed cohort live verification (6 records: `GENELEM:0274`, `0384`, `0456`, `0467`, `0468`, `0469`):** All 6 remaining unmigrated `L5` (`epistemic_status: "disputed"`) records were live-verified against Europe PMC (cross-checked on National Center for Biotechnology Information (NCBI) PubMed) and EBI OLS4, assigned `record_kind: "genomic_context"`, `claim_assessment: "ai_assisted"`, `expert_review: "none"`, `source_access: "abstract_only"`, `xref_mapping: "not_applicable"`, and conservative `needs_verification: true`.
- **Newly live-verified primary and review PMIDs (Europe PMC, 2026-12-03):**
  - Transcriptional condensates and liquid-liquid phase separation (`0274`, `0384`): `PMID:29930091` (Sabari et al. 2018, Science), `PMID:29930094` (Cho et al. 2018, Science), `PMID:31038454` (McSwiggen et al. 2019, eLife, `supports_dispute`), `PMID:31594803` (McSwiggen et al. 2019, Genes Dev, `supports_dispute`), `PMID:35537448` (Trojanowski et al. 2022, Mol Cell, `supports_dispute`), `PMID:33814344` (Duster et al. 2021, J Biol Chem, `supports_dispute`).
  - Mitochondrial G-quadruplex context (`0456`): `PMID:25124333` (Dong et al. 2014, BMC Genomics), `PMID:25193669` (Bharti et al. 2014, J Biol Chem), `PMID:22965135` (Wanrooij et al. 2012, Nucleic Acids Res), `PMID:37351621` (Doimo et al. 2023, Nucleic Acids Res, `supports_dispute`), `PMID:29033127` (Hillen et al. 2017, Cell, `supports_dispute`).
  - Disputed topologically associating domain (TAD)-necessity locus (`0467`): `PMID:25959774` (Lupianez et al. 2015, Cell), `PMID:31358994` (Despang et al. 2019, Nat Genet, `supports_dispute`), `PMID:31308546` (Ghavi-Helm et al. 2019, Nat Genet, `supports_dispute`).
  - Disputed dual-coding locus (`0468`): `PMID:17511511` (Chung et al. 2007, PLoS Comput Biol), `PMID:22593554` (Michel et al. 2012, Genome Res), `PMID:23950983` (Vanderperre et al. 2013, PLoS One), `PMID:29982784` (Abascal et al. 2018, Nucleic Acids Res, `supports_dispute`), `PMID:37572790` (Prensner et al. 2023, Mol Cell Proteomics, `supports_dispute`).
  - Disputed overlapping-gene annotation (`0469`): `PMID:20967262` (Prakash et al. 2010, PLoS One), `PMID:26110515` (Frankish et al. 2015, BMC Genomics, `supports_dispute`), `PMID:25765860` (Zhao and Zhang 2015, BMC Genomics, `supports_dispute`), `PMID:28241135` (Hon et al. 2017, Nature), `PMID:35388217` (Morales et al. 2022, Nature).
- **Live EBI OLS4 ontology checks (2026-12-03):** Confirmed no active SO terms represent disputed condensate/phase-separation regions (`0274`, `0384`) or disputed dual-coding loci (`0468`), and confirmed canonical terms `SO:0000003` (`G_quartet`), `SO:0002305` (`topologically_associated_domain_boundary`), and `SO:0000068` (`overlapping`) do not match the disputed context or annotation-disagreement classes (`0456`, `0467`, `0469`), recording `xref_mapping: "not_applicable"` across all 6 records consistently with `GENELEM:0385`.

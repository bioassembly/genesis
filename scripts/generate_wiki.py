#!/usr/bin/env python3
"""Generate on-demand Markdown reference pages for each domain and subclass. Stdlib only.

Reads data/taxonomy.json + data/elements.json, writes git-ignored docs/wiki/.
Per-subclass pages pull motif/evidence/examples from matching element
records; unmatched fields marked needs verification.
"""
import json
from catalog import ROOT, parse_taxonomy, public_projection, release_version

DOMAIN_INFO = {
"A": dict(title="Protein-coding gene elements",
 defn="DNA encoding or directly controlling a protein product: coding sequence plus codon-level signals (start/stop context, recoding sites, codon bias) and transcriptional unit architecture (mono/polycistronic, fusion, readthrough).",
 mech="Codon triplets translated by ribosome. Start context tunes initiation rate; stop context tunes termination vs readthrough; rare-codon clusters slow elongation (co-translational folding); frameshift/readthrough sites redirect frame via stimulatory structures.",
 orgs="Universal: bacteria, archaea, eukaryotes, viruses, organelles (variant genetic codes in mitochondria/plastids, needs verification per lineage).",
 detect="ORF prediction + RNA-seq + ribosome profiling + mass spectrometry; comparative genomics for conservation.",
 dbs="GENCODE, RefSeq, UniProt, Ensembl, Rfam (recoding), OMIM (disease variants).",
 openq="Extent of functional readthrough/frameshifting in mammals; codon-bias causality vs correlation.",
 ev="L1"),
"B": dict(title="Regulatory DNA elements",
 defn="Cis-acting non-coding DNA controlling transcription level, timing, and cell-type specificity: promoters, enhancers, silencers, insulators, response elements, operators, and combinatorial modules.",
 mech="TF binding recruits coactivators/corepressors, Mediator, remodelers; enhancers contact promoters via looping (CTCF/cohesin-constrained); insulators block contact or heterochromatin spread.",
 orgs="Promoters/operators universal; distal enhancers mainly metazoan; UAS in yeast; LCR paradigm in vertebrates.",
 detect="ATAC-seq, DNase-seq, ChIP-seq (TF/histone), reporter assays (MPRA/STARR-seq), CRISPRi/a screens, Hi-C/Capture-C.",
 dbs="ENCODE, Ensembl Regulatory Build, JASPAR, dbSUPER, FANTOM5, GENCODE.",
 openq="Grammar rules mapping TF combinations to output; shadow-enhancer redundancy scope; promoter-enhancer compatibility code.",
 ev="L1 (class); individual loci L2-L6."),
"C": dict(title="Transcription-related elements",
 defn="Core promoter motifs, TSS architecture, pausing/attenuation signals, terminators, and 3'-end formation signals governing RNA polymerase initiation, elongation, and termination.",
 mech="GTFs assemble PIC on core motifs; Pol II pauses via NELF/DSIF then releases via P-TEFb; bacterial attenuators couple translation to termination; CPSF/CstF recognize poly(A) signals.",
 orgs="TATA/Inr/DPE broadly eukaryotic; BRE/DCE metazoan-enriched; attenuators/riboswitches bacterial; rut/Rho bacterial.",
 detect="CAGE/RAMPAGE (TSS), PRO-seq/GRO-seq (pausing), RNA-seq/3'-seq (termini), in vitro transcription.",
 dbs="GENCODE, FANTOM5, JASPAR, RegulonDB (bacterial), Term-seq atlases (needs verification).",
 openq="Pause-release regulatory logic; terminator readthrough extent in eukaryotes.",
 ev="L1"),
"D": dict(title="RNA-processing elements",
 defn="Splice signals, auxiliary splicing regulators, and RNA-maturation contexts (editing, backsplicing, NMD triggers) encoded in DNA.",
 mech="U1/U2AF recognize donor/acceptor; branch-point adenosine forms lariat; SR/hnRNP proteins bound at ESE/ESS/ISE/ISS tune exon inclusion; cryptic sites activate on mutation.",
 orgs="Spliceosomal introns in most eukaryotes; rare in some protists; backsplicing widespread in metazoans.",
 detect="RNA-seq (split reads), minigene reporters, CLIP-seq of splicing factors, splice-AI prediction + validation.",
 dbs="GENCODE, SpliceAid (needs verification), Rfam, ClinVar (splice variants).",
 openq="Tissue-specific splicing code completeness; recursive splicing prevalence.",
 ev="L1"),
"E": dict(title="Translation-related elements",
 defn="UTR signals, ribosome-recruitment sites, upstream ORFs, and stability/localization determinants controlling protein output per mRNA.",
 mech="SD pairs 16S rRNA (bacteria); Kozak context sets scanning efficiency (eukaryotes); uORFs repress main ORF; IRES/CITE recruit ribosomes internally; AREs recruit decay factors.",
 orgs="SD bacterial/plastid; Kozak eukaryotic; IRES viral + some cellular (disputed extent); SECIS selenoproteins widespread.",
 detect="Ribosome profiling, reporter assays, RNA stability time-courses, CLIP of RBPs.",
 dbs="GENCODE UTR annotations, IRESdb (needs verification), ARED, Rfam.",
 openq="Cellular IRES prevalence under stress; uORF variant pathogenicity.",
 ev="L1"),
"F": dict(title="Non-coding RNA gene elements",
 defn="Loci encoding functional RNAs: mi/sno/sn/lnc/t/rRNAs, piRNA clusters, ribozymes, aptamers, riboswitch templates.",
 mech="Transcribed then processed (Drosha/Dicer for miRNA; snoRNP-guided modification; spliceosomal catalysis); riboswitch/T-box leaders sense metabolites via aptamer-domain folding.",
 orgs="t/r/snRNAs universal; miRNAs plants+animals; piRNAs animals; CRISPR-adjacent leaders prokaryotic (see category cross-ref).",
 detect="small RNA-seq, RNA-seq, Ribo-seq exclusion, comparative structure (Rfam covariance), knockout phenotypes.",
 dbs="miRBase, Rfam, GtRNAdb, snoRNABase (needs verification), GENCODE lncRNA.",
 openq="lncRNA functional fraction; de-novo annotation false-positive rate.",
 ev="L1 (established families); L3-L6 for novel lncRNAs."),
"G": dict(title="Structural chromosome elements",
 defn="Centromeres, telomeres, heterochromatin domains, partitioning sites, and SMC/cohesion contexts ensuring segregation and nuclear architecture.",
 mech="CENP-A chromatin builds kinetochore; shelterin protects telomeres; ParABS partitions replicons; condensin/cohesin organize chromatids.",
 orgs="Point centromeres budding yeast; regional centromeres most eukaryotes; TTAGGG telomeres vertebrates (variants elsewhere).",
 detect="ChIP-seq (CENP-A, shelterin), cytogenetics/FISH, segregation assays, Hi-C.",
 dbs="GENCODE, TelomeraseDB (needs verification), SGD (yeast point CEN).",
 openq="Centromere specification epigenetics; neocentromere formation rules.",
 ev="L1"),
"H": dict(title="Replication elements",
 defn="Origins, fork barriers, terminators, timing domains, and structure-prone sequences governing genome duplication.",
 mech="Initiators (DnaA/ORC) melt AT-rich DUE and load helicase; Tus-ter and Fob1-RFB arrest forks polarly; R-loops/G4s stall forks.",
 orgs="oriC bacteria; ARS yeast; ORC-metazoan origins (sequence-degenerate); OH/OL mitochondria; oriLyt viruses.",
 detect="Repli-seq, Okazaki-seq, origin mapping (SNS-seq, ORC ChIP), 2D gels for barriers.",
 dbs="DoriC, OriDB (needs verification), RefSeq.",
 openq="Metazoan origin specification code; R-loop causality in instability.",
 ev="L1 (model systems); L2-L3 elsewhere."),
"I": dict(title="Recombination elements",
 defn="Hotspots, site-specific targets (lox/FRT/att/RSS), homology arms, and HDR templates directing programmed or induced rearrangement.",
 mech="Spo11/PRDM9-marked hotspots initiate meiotic DSBs; Cre/Flp catalyze strand exchange between 34-48 bp targets; homology arms template HDR.",
 orgs="Chi/RecBCD bacteria; PRDM9 mammals; RSS jawed vertebrates; lox/FRT synthetic use across systems.",
 detect="Sperm-typing/MLH1 maps, ChIP (PRDM9), reporter recombination assays, HDR efficiency assays.",
 dbs="IMGT (RSS), Addgene (lox/FRT vectors), SGD, RefSeq.",
 openq="PRDM9-independent hotspot determinants; off-target recombination rates.",
 ev="L1"),
"J": dict(title="Repair-related sequence contexts",
 defn="Damage-prone motifs and repair-pathway contexts: fragile sites, DSB-prone regions, lesion-prone runs, NHEJ/MMR/BER/NER substrates.",
 mech="Structure-forming repeats stall forks and break; dipyrimidine runs dimerize under UV; G-runs oxidize; microhomology patches bias MMEJ outcomes.",
 orgs="Broadly conserved chemistry; fragile-site loci species-specific.",
 detect="END-seq/BLESS (breaks), mutation-accumulation sequencing, repair-reporter assays, GWAS of rearrangements.",
 dbs="ClinVar, COSMIC (breakpoints), dbVar (needs verification).",
 openq="Causality of motifs vs chromatin context in fragility.",
 ev="L2 (locus-dependent); L3 for predicted."),
"K": dict(title="Mobile genetic elements",
 defn="Transposons, retrotransposons, IS elements, integrons, ICEs, mobile introns, and homing-endonuclease targets capable of movement or capture.",
 mech="Cut-and-paste (TIR + transposase); copy-and-paste via RNA (LINE/LTR); rolling-circle (helitron); site-specific capture (integron attI/attC).",
 orgs="All domains; LINE/SINE/LTR in mammals; IS in bacteria; helitrons in plants/animals.",
 detect="Repeat annotation (RepeatMasker/Dfam), insertion polymorphism, transposition assays, long-read assemblies.",
 dbs="Dfam, Repbase (needs verification), ISfinder, INTEGRALL.",
 openq="Active copy census per genome; horizontal-transfer frequency.",
 ev="L1"),
"L": dict(title="Repetitive DNA elements",
 defn="Tandem and interspersed repeats, duplications, CNVs, and symmetry features (palindromes, mirror repeats) shaping structure and variation.",
 mech="Slippage expands STRs; NAHR between segmental duplications rearranges; palindromes extrude cruciforms; G-rich runs form G4s.",
 orgs="Universal; repeat landscapes lineage-specific.",
 detect="RepeatMasker/TRF, long-read assembly, fiber-FISH, expansion testing (clinical).",
 dbs="Dfam, UCSC tracks, ClinVar (expansions), dbVar.",
 openq="Pathogenic expansion thresholds; functional vs neutral repeat fraction.",
 ev="L1"),
"M": dict(title="Epigenomic and chromatin-associated elements",
 defn="Methylation-sensitive regions, imprinting/XCI loci, accessibility sites, nucleosome-positioning sequences, and architectural protein sites.",
 mech="CpG methylation represses via MBD/HDAC; CTCF/cohesin loop domains; Polycomb deposits H3K27me3; pioneer factors open closed chromatin.",
 orgs="CpG islands vertebrates; imprinting therians; XCI eutherians; CTCF bilaterians (needs verification for absences).",
 detect="WGBS/EM-seq, ChIP-seq, ATAC/DNase-seq, Hi-C, allele-specific assays.",
 dbs="ENCODE, Roadmap (needs verification), JASPAR (CTCF MA0139).",
 openq="Causal TF-vs-methylation order; TAD-function causality (disputed scope).",
 ev="L1 (marks); L2-L5 for function."),
"N": dict(title="Genome organization elements",
 defn="TAD boundaries, deserts, synteny blocks, operons/regulons, gene clusters, islands, conserved non-coding blocks, and safe-harbor loci.",
 mech="Boundaries partition regulatory neighborhoods; operons co-transcribe pathways; islands integrate via att sites; CNEs act as developmental enhancers.",
 orgs="Operons bacteria/archaea; TADs metazoans (debated in yeast/plants, disputed); safe harbors engineered per species.",
 detect="Hi-C, synteny alignment, RNA-seq operon mapping, transgenesis of CNEs, targeted-integration assays.",
 dbs="ENCODE, MIBiG (BGCs), UCSC conservation, Addgene (safe-harbor vectors).",
 openq="TAD necessity for most genes (contested); CNE target assignment.",
 ev="L1-L2; L3 for predicted CNEs."),
"O": dict(title="Evolutionary and comparative elements",
 defn="Orthology/synteny anchors, fossils, domesticated transposases, exaptations, accelerated regions, sweep/conversion contexts, de-novo birth loci.",
 mech="Purifying selection preserves function; exaptation rewires transposon/viral sequence into regulation; biased conversion mimics selection.",
 orgs="Cross-species by definition; HARs primate; PRDM9-independent hotspots dogs/birds (needs verification).",
 detect="Whole-genome alignment, phyloP/phastCons, dN/dS, McDonald-Kreitman, ancient-DNA comparison.",
 dbs="UCSC conservation, Ensembl Compara, UCbase (needs verification).",
 openq="Adaptive vs neutral interpretation of acceleration; de-novo gene validation rate.",
 ev="L2-L3; L5 for disputed adaptive claims."),
"P": dict(title="Pseudogenes and degenerate elements",
 defn="Disabled gene copies and relic regulatory/splice/transposon sequences: processed, unprocessed, unitary, polymorphic pseudogenes and relics.",
 mech="Retrotransposition (processed: intronless + polyA remnant + TSD) or duplication + disablement (stops/frameshifts); some transcribe and regulate via miRNA sponging/antisense (locus-specific).",
 orgs="All genomes; unitary pseudogenes mark lineage-specific loss.",
 detect="Comparative annotation (GENCODE/RefSeq pipelines), RNA-seq of transcription, dN/dS relaxation.",
 dbs="GENCODE, RefSeq, Pseudogene.org (needs verification).",
 openq="Functional pseudogene fraction (contested); polymorphic-pseudogene trait effects.",
 ev="L1 (annotation); L2-L5 for function claims."),
"Q": dict(title="Viral and plasmid elements",
 defn="Viral enhancers/promoters/latency controls/termini/packaging signals and plasmid origins, copy-control, addiction, and transfer modules. Annotation level only.",
 mech="Compact strong control regions; ITR/LTR hairpins prime replication; psi/RRE direct packaging/export; oriT nicks for transfer; TA modules post-segregationally maintain plasmids.",
 orgs="Per virus/plasmid host range; AAV/lentiviral elements in vectors; oriT/IS in mobilizable plasmids.",
 detect="Vector sequencing, packaging assays (counts only, no protocol detail), replication assays, comparative genomics.",
 dbs="Addgene, NCBI Viral Genomes, PlasmidFinder (needs verification).",
 openq="Attenuation stability; vector recombination rates.",
 ev="L1. Safety: annotation only; split/SIN design assumed; no rescue protocols."),
"R": dict(title="Organelle DNA elements",
 defn="Mitochondrial/plastid promoters, replication origins, termination sites, introns, IRs, and nuclear-transfer (NUMT/NUPT) contexts.",
 mech="Phage-type + bacterial-type RNA polymerases transcribe polycistronic units; strand-asymmetric replication (OH/OL); group I/II introns self-splice; MTERF terminates.",
 orgs="Mitochondria (animals/fungi/plants, lineage-specific codes); plastids (plants/algae).",
 detect="Organelle RNA-seq, in organello transcription, replication mapping, long-read organelle assembly.",
 dbs="RefSeq organelles, MitoMap (needs verification), ChloroplastDB (needs verification).",
 openq="Replication models (strand-asymmetric vs coupled, disputed); NUMT/NUPT functional impact.",
 ev="L1-L2; L5 for disputed models."),
"S": dict(title="Synthetic biology parts",
 defn="Standardized engineered parts: promoters, operators, RBSs, terminators, reporters, tags, linkers, barcodes/adapters, circuits, sensors, CRISPR cassettes, assembly helpers, containment modules.",
 mech="Same biophysics as natural counterparts, characterized in chassis; composability via assembly standards (BioBrick/Golden Gate/Gibson); logic via repressor cascades.",
 orgs="Characterized per chassis (E. coli, yeast, mammalian lines, cell-free); portability not assumed.",
 detect="Flow cytometry/plate-reader characterization, sequencing verification, growth-burden assays.",
 dbs="iGEM Registry, Addgene, SBOL Stack (needs verification), FPbase (needs verification).",
 openq="Context-dependence prediction; burden/orthogonality at scale.",
 ev="L1 in tested chassis; L3 elsewhere."),
"U": dict(title="Unclassified, candidate, predicted, and disputed elements",
 defn="GWAS/eQTL-only candidates, chromatin-only predicted enhancers, orphan signals, conserved blocks of unknown function, and loci with conflicting annotation.",
 mech="Unknown or contested; recorded to prevent silent promotion into functional categories.",
 orgs="As reported; do not generalize without replication.",
 detect="Requires independent replication + perturbation (CRISPR) before promotion.",
 dbs="GWAS Catalog, GTEx (needs verification), ENCODE (candidate tracks).",
 openq="Which candidates replicate; resolution of conflicting annotations.",
 ev="L4-L6. Promotion requires L2 evidence."),
}

# Curated per-subclass notes for high-traffic subclasses: (examples, motif, related, openq)
SUBCLASS_NOTES = {
"TATA_box": ("Adenovirus MLP, SV40 early, yeast HIS3 (needs verification)", "TATAWAAR", "Inr, DPE, BREu/BREd, TSS cluster", "TATA-less PIC assembly rules"),
"enhancer": ("beta-globin HS2, Shh ZRS, eve stripe 2 (Drosophila)", "TF-dependent", "silencer, insulator, LCR, super-enhancer", "compatibility code with promoters"),
"super_enhancer": ("MYC, OCT4/NANOG loci (needs verification)", "MED1/BRD4-loaded cluster", "stretch enhancer, LCR", "discrete entity vs threshold (disputed)"),
"CTCF_binding_site": ("H19/IGF2 ICR, beta-globin HS5", "CCGCNGGNGGCAG", "cohesin site, TAD boundary, insulator", "causal role in most loops (contested scope)"),
"splice_donor_GT": ("GT-AG introns genome-wide", "MAG|GURAGU", "acceptor, branch point, PPT", "non-canonical GC-AG/AT-AC frequency"),
"Shine_Dalgarno_SD": ("E. coli lacZ, phage lambda cI", "AGGAGG", "Kozak (eukaryotic analogue), start codon", "spacing-to-start optimality rules"),
"origin_of_replication_oriC": ("E. coli oriC, B. subtilis oriC", "TTATCCACA DnaA box", "ARS, DnaA box, ter", "firing-timing control"),
"loxP_site": ("ROSA26 floxed alleles, Brainbow (needs verification)", "ATAACTTCGTATA-NNNN-TATACGAAGTTAT", "FRT, rox, vox, att", "cryptic lox-like off-targets"),
"CpG_island": ("HOX clusters, housekeeping promoters", "GC>=50%, O/E>=0.6, len>=200", "shore/shelf, ICR", "methylation-causality direction"),
"AAV_ITR": ("AAV2 ITR in vectors", "145-nt T-hairpin", "lentiviral LTR, plasmid ori", "rep-mediated integration (needs verification)"),
"CRISPR_target_protospacer_plus_PAM": ("EMX1, VEGFA test loci", "NGG (SpCas9)", "gRNA cassette, scaffold", "off-target prediction accuracy"),
}

PAGE_TEMPLATE = """# {title}

| Field | Value |
|---|---|
| GENESIS category | {cat}: {domain} |
| Subclass key | `{key}` |
| Record kind | `{record_kind}` |
| Epistemic status | `{epistemic_status}` |
| Sequence Ontology | {so} |
| Evidence / confidence | {ev} |
| Verification | {verif} |
| Review summary | {review_summary} |

## 1. Definition

{defn}

## 2. Molecular mechanism

{mech}

## 3. Known examples

{examples}

## 4. Sequence features / motifs

- Motif/consensus: `{motif}`
- Length range: {length}
- Sequence properties: {seqprops}

## 5. Organisms / distribution

{orgs}

## 6. Experimental detection methods

{detect}

## 7. Databases / identifiers

{dbs}

## 8. Related elements

{related}

## 9. Open questions

{openq}

## 10. Evidence level and confidence

- Level: {ev}. {evnote}
- Experimental tags (where curated): {tags}

## 11. Uncertain / disputed claims

{disputed}

---
*Source: GENESIS living inventory v{ver}. "needs verification" marks uncurated claims.*
"""

DOMAIN_TEMPLATE = """# {title} (Category {cat})
| Field | Value |
|---|---|
| Subclasses | {n} |
| Sequence Ontology | {so} |
| Evidence / confidence | {ev} |

## 1. Definition

{defn}

## 2. Molecular mechanism

{mech}

## 3. Known examples

Representative subclasses: {sublist}.

## 4. Sequence features / motifs

Motifs curated per subclass page; domain-wide consensus generally absent except noted motifs.

## 5. Organisms / distribution

{orgs}

## 6. Experimental detection methods

{detect}

## 7. Databases / identifiers

{dbs}

## 8. Related elements

See subclass pages. (`data/relationships.json` is currently a reserved unpopulated predicate vocabulary.)

## 9. Open questions

{openq}

## 10. Evidence level and confidence

{ev}. Subclass pages carry per-element tags from `data/elements.json`.

## 11. Uncertain / disputed claims

Subclass pages flag disputes explicitly; domain-level disputes noted above where present.

---
*Subclass pages: {links}*
"""

def main():
    domains = parse_taxonomy()
    data = json.loads((ROOT / "data" / "elements.json").read_text())
    ver = release_version()
    by_sub = {}
    for e in data["elements"]:
        by_sub.setdefault((e["category"], e.get("subcategory", "")), []).append(public_projection(e))
    outdir = ROOT / "docs" / "wiki"
    outdir.mkdir(parents=True, exist_ok=True)
    index = ["# GENESIS wiki index", ""]
    total = 0
    for letter in sorted(domains):
        d = domains[letter]
        info = DOMAIN_INFO.get(letter, dict(title=d["name"], defn="See taxonomy.",
            mech="needs verification.", orgs="needs verification.",
            detect="needs verification.", dbs="needs verification.",
            openq="needs verification.", ev="L6"))
        subs = d["subclasses"]
        links = ", ".join(f"[{s}]({s}.md)" for s in subs)
        sublist = ", ".join(f"`{s}`" for s in subs[:12]) + (" …" if len(subs) > 12 else "")
        (outdir / f"DOMAIN_{letter}_{d['name']}.md").write_text(DOMAIN_TEMPLATE.format(
            title=info["title"], cat=letter, n=len(subs), so=d["so"] or "needs verification",
            ev=info["ev"], defn=info["defn"], mech=info["mech"], sublist=sublist,
            orgs=info["orgs"], detect=info["detect"], dbs=info["dbs"],
            openq=info["openq"], links=links))
        total += 1
        index.append(f"- [{letter}: {info['title']}](DOMAIN_{letter}_{d['name']}.md) ({len(subs)} subclasses)")
        for s in subs:
            recs = by_sub.get((letter, s), [])
            restricted = bool(recs and recs[0].get("safety_flags"))
            if recs:
                r0 = recs[0]
                motif = r0.get("motif") or "needs verification"
                length = r0.get("length_range") or "needs verification"
                tags = ", ".join(r0.get("experimental_evidence", [])) or "none curated"
                ev = r0.get("confidence", "L6")
                record_kind = r0.get("record_kind", "unclassified")
                epistemic_status = r0.get("epistemic_status", "unreviewed")
                verif_obj = r0.get("verification", {})
                review_summary = (
                    f"citation metadata: {verif_obj.get('citation_metadata', 'unchecked')}; "
                    f"claim assessment: {verif_obj.get('claim_assessment', 'unassessed')}; "
                    f"expert review: {verif_obj.get('expert_review', 'none')}"
                )
                seqprops = r0.get("sequence_properties") or "needs verification"
                dbs = r0.get("databases", {}).get("mappings", "needs verification")
                so = "; ".join(r0.get("ontology_terms", [])) or d["so"] or "needs verification"
                verif = "needs verification" if r0.get("needs_verification") else "record verification flag not set"
                n_extra = len(recs) - 1
                ex_extra = f" (+{n_extra} related inventory record(s))" if n_extra else ""
            else:
                motif, length, tags, ev = "needs verification", "needs verification", "none curated", "L6"
                record_kind, epistemic_status = "unclassified", "unreviewed"
                review_summary = "citation metadata: unchecked; claim assessment: unassessed; expert review: none"
                seqprops, dbs = "needs verification", "needs verification"
                so = d["so"] or "needs verification"
                verif, ex_extra = "needs verification (no inventory record yet)", ""
            note = SUBCLASS_NOTES.get(s, ("needs verification", "", "", ""))
            examples, motif_n, related_n, openq_n = note
            if recs:
                r0 = recs[0]
                subclass_defn = r0.get("definition") or f"Subclass `{s}`. Definition pending (needs verification)."
                role = r0.get("biological_role") or ""
                rec_mech = r0.get("mechanism") or ""
                if rec_mech and "needs verification: see references" not in rec_mech:
                    mech_text = rec_mech
                else:
                    mech_text = "Subclass mechanism pending curation (needs verification). See the domain page for context."
                rec_orgs = r0.get("organism_examples") or []
                if rec_orgs:
                    orgs_text = ", ".join(rec_orgs) + ". " + info["orgs"] + " (Domain-level context; subclass detail pending, needs verification.)"
                else:
                    orgs_text = info["orgs"] + " (Domain-level context; subclass detail pending, needs verification.)"
                rec_int = r0.get("molecular_interactions") or []
                related_extra = (" Interacting molecules: " + ", ".join(rec_int) + ".") if rec_int else ""
                rec_refs = r0.get("references") or ""
                refs_text = (" References: " + rec_refs) if rec_refs and rec_refs != "needs verification" else ""
                rec_lims = r0.get("verification", {}).get("limitations") or []
                lim_text = "\n".join(f"- {item}" for item in rec_lims)
            else:
                subclass_defn = f"Subclass `{s}` of {info['title']}. Full definition pending curation (needs verification)."
                mech_text = "Subclass mechanism pending curation (needs verification). See the domain page for context."
                orgs_text, related_extra, refs_text, lim_text = info["orgs"] + " (Domain-level context; subclass detail pending, needs verification.)", "", "", ""
            page = PAGE_TEMPLATE.format(
                title=s.replace("_", " "), cat=letter, domain=info["title"], key=s,
                record_kind=record_kind, epistemic_status=epistemic_status,
                so=so, ev=ev, verif=verif, review_summary=review_summary,
                defn=subclass_defn, mech=mech_text, examples=f"- {examples}{ex_extra}",
                motif="Withheld for annotation-only records." if restricted else motif_n or motif,
                length="Withheld" if restricted else length, seqprops="Withheld" if restricted else seqprops,
                orgs=orgs_text, detect=info["detect"], dbs=dbs,
                related=(related_n or "See domain page for sibling subclasses.") + related_extra,
                openq=lim_text or (f"- {openq_n}" if openq_n else f"- {info['openq']}"),
                evnote=("Curated from inventory record." + refs_text) if recs else "No inventory record; placeholder.",
                tags=tags,
                ver=ver,
                disputed=("None recorded; general domain disputes (if any) noted on domain page." if ev in ("L1", "L2") and epistemic_status != "disputed"
                          else "Claim status uncertain or contested: needs verification before relying on it."))
            (outdir / f"{s}.md").write_text(page)
            total += 1
    expected = {f"DOMAIN_{letter}_{d['name']}.md" for letter, d in domains.items()}
    expected.update(f"{term}.md" for d in domains.values() for term in d["subclasses"])
    for old_page in outdir.glob("*.md"):
        if old_page.name not in expected and old_page.name != "index.md":
            old_page.unlink()
    (outdir / "index.md").write_text("\n".join(index) + "\n")
    print(f"wrote {total} pages + index")

if __name__ == "__main__":
    main()

/** Plain-word guide to classification domains A to S and U.
 * Display text only; keys and record categories are unchanged.
 */
export const CATEGORY_GUIDE: Record<string, { title: string; blurb: string }> = {
  A: { title: 'Protein recipes', blurb: 'Protein-coding parts and their start, stop, codon, and recoding signals.' },
  B: { title: 'Big switches', blurb: 'Promoters, enhancers, silencers, insulators, operators, and cis-regulatory modules. For core initiation and termination signals, see C.' },
  C: { title: 'Start and stop print', blurb: 'Core promoter motifs, transcription start site (TSS) clusters, pausing elements, terminators, and polyadenylation signals.' },
  D: { title: 'RNA splicing signals', blurb: 'Cut-and-paste marks inside nascent RNA: donors, acceptors, branch points, and splicing regulators.' },
  E: { title: 'Protein-making signals', blurb: 'Signals in untranslated regions (UTRs) that govern ribosome recruitment, translation rate, localization, and mRNA stability.' },
  F: { title: 'RNA genes', blurb: 'Loci whose product is a functional non-coding RNA instead of a protein.' },
  G: { title: 'Chromosome landmarks', blurb: 'Centromeres, telomeres, partitioning sites, cohesion contexts, and heterochromatin domains.' },
  H: { title: 'Copying starts and stops', blurb: 'Replication origins, fork barriers, terminators, timing domains, and replication-stress contexts.' },
  I: { title: 'Rearranging marks', blurb: 'Recombination hotspots, site-specific recombinase targets (loxP, FRT, rox, att), and homology-directed repair templates.' },
  J: { title: 'Damage and repair notes', blurb: 'Descriptive contexts for fragile sites, lesion-prone runs, and DNA repair pathways.' },
  K: { title: 'Jumping genes', blurb: 'Mobile genetic elements, transposon terminal repeats, retrotransposons, and mobile introns.' },
  L: { title: 'Repeated and structured DNA', blurb: 'Tandem and interspersed repeats, expansion contexts, symmetries, and non-B DNA sequence features.' },
  M: { title: 'Packaging and access', blurb: 'Epigenomic marks, CpG islands, chromatin loop anchors, lamina domains, and nucleosome-free regions.' },
  N: { title: 'Neighborhood layout', blurb: 'Higher-order genome organization: boundaries, operons, gene clusters, genomic islands, conserved blocks, and safe-harbor loci.' },
  O: { title: 'Evolution leftovers', blurb: 'Orthology anchors, domesticated transposases, molecular fossils, accelerated regions, and exapted elements.' },
  P: { title: 'Faded copies', blurb: 'Pseudogenes and degenerate regulatory or splice relics.' },
  Q: { title: 'Virus and plasmid parts', blurb: 'Viral and plasmid control, packaging, and partitioning elements. Flagged entries stay annotation-only.' },
  R: { title: 'Organelle DNA', blurb: 'Mitochondrial and plastid promoters, origins, introns, and nuclear-transfer contexts.' },
  S: { title: 'Human-made standard parts', blurb: 'Engineered synthetic biology parts: promoters, tags, reporters, sensors, circuits, assembly scars, and neutral spacers.' },
  U: { title: 'Holding area', blurb: 'Candidate, predicted, or disputed loci without enough evidence to classify elsewhere.' },
};

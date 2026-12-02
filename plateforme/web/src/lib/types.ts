// Formes des réponses du serveur (plateforme/api/main.py).
export type Statut = "nouveau" | "en_cours" | "a_trancher" | "decide";

export interface Membre { id: string; nom: string; role: string }

export interface Passage {
  id: string; nom: string; exporte_le: string; comptes_analyses: number; comptes_retenus: number; alertes: number;
  signature: { moi: string; version: number | string; fichier: string }; libelle?: string;
}

export interface Session {
  passage: Passage; avertissement: string; equipe: Membre[]; moi: Membre | null; a_traiter: number;
}

export interface CompteResume {
  id: string; pseudo: string; nom: string | null; plateforme: string; alerte: boolean; retenu: boolean;
  etiquette: number | null;
}

export interface LigneAlerte extends CompteResume {
  raison: string; n_raisons: number; statut: Statut; deja_verifie?: string | null; assigne: string | null; assigne_nom: string | null;
  derniere_publication: string | null; score: number;
}

export interface MediaResume {
  id: string; type?: "video" | "image"; disponible?: boolean; post?: string; compte?: string; plateforme?: string;
  n_comptes?: number; texte_lu?: string | null; voix?: string | null;
}

export interface LectureIA {
  post_id: string; accusation_contre_une_personne?: boolean; personne_visee?: string | null; lien_avec?: string | null;
  accusation?: string | null; media_presente_comme_source?: string | null; denonce_ou_refute?: boolean; resume?: string;
}

export interface Publication {
  id: string; url: string | null; compte: string; pseudo: string; plateforme: string; date: string | null;
  texte: string; cite: string | null; repond_a: string | null; vues: number | null; medias: MediaResume[];
  lecture_ia: LectureIA | null;
}

export interface Extrait {
  date: string | null; lien: string; texte: string; contexte: string; texte_lu: string | null; medias: string[];
}

export interface Raison {
  regle: string; libelle: string; preuve: string; source: string; poids: number | null; extraits: Extrait[];
  comptes_cites?: { pseudo: string; id?: string; retenu?: boolean }[]; famille?: string | null;
}

export interface AvisEnregistre {
  id: number; analyste: string; analyste_nom: string; verdict: string; verdict_libelle: string;
  commentaire: string | null; le: string;
}

export interface Suivi { statut: Statut; statut_libelle: string; assigne: string | null; assigne_nom: string | null; maj: string | null }

export interface Groupe { groupe: number; n_comptes: number; n_alertes: number; comptes: string; pourquoi: string }

export interface Fiche extends CompteResume {
  description: string | null; cree_le: string | null; abonnes: number | null; abonnements: number | null;
  n_publications_plateforme: number | null; n_publications: number; n_medias: number; role: string | null;
  score_regles: number; signes: string[]; raisons: Raison[];
  scores: Record<string, number>; rangs: Record<string, number>; pourquoi_retenu: string[];
  source_etiquette: string | null; lectures_ia: LectureIA[]; publications: Publication[]; medias: MediaResume[];
  comptes_lies: (CompteResume & { lien: string[] })[]; n_comptes_lies: number; groupe: Groupe | null;
  visuelle: null | {
    type: "correspondance" | "media"; media: string; media_type?: string; post?: string; date?: string;
    nom_lu?: string; texte_lu?: string | null; lecture_ia?: LectureIA | null; reference?: string; cos?: number;
  };
  suivi: Suivi; avis: AvisEnregistre[]; mon_avis: AvisEnregistre | null; signale_le: string; passage: string;
}

export interface OperationResume {
  id: string; type: "documentee" | "detectee"; date: string; titre: string; cible: string; recit: string;
  lien: string | null; plateformes?: string[]; n_comptes?: number; comptes?: string[]; moi?: string;
  captures?: { fichier: string; contenu: string; operation: string }[]; media?: string; sous_titre?: string; n_reprises?: number;
}

export interface OperationDetail extends Omit<OperationResume, "comptes"> {
  comptes: CompteResume[]; medias_imites?: { nom: string; n: number }[]; publication?: Publication | null;
}

export interface Source { n: number; type: string; titre: string; lien: string; detail?: string | null }
export interface Phrase { texte: string; sources: number[] }
export interface ReponseIA {
  erreur?: string; suffisant?: boolean; phrases?: Phrase[]; sources?: Source[]; question?: string; genere_le?: string;
  titre?: string; sous?: string; champs?: { nom: string; valeur: string }[]; media?: string; deja_calculee?: boolean; occupee?: boolean;
}

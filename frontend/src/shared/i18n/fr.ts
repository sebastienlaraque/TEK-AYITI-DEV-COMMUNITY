const fr = {
  common: {
    loading: 'Chargement…', retry: 'Réessayer', save: 'Enregistrer', cancel: 'Annuler', saved: 'Modifications enregistrées.',
    unexpected: 'Une erreur inattendue est survenue. Réessayez.', network: 'Impossible de joindre le serveur. Vérifiez votre connexion.',
    skipToContent: 'Aller au contenu',
  },
  nav: {
    home: 'Accueil', dashboard: 'Tableau de bord', profile: 'Mon profil', users: 'Utilisateurs', login: 'Connexion',
    register: 'Créer un compte', logout: 'Déconnexion', menu: 'Menu', theme: 'Changer de thème', language: 'Langue',
    mainNav: 'Navigation principale',
  },
  roles: { student: 'Étudiant', mentor: 'Professeur', admin: 'Administrateur' },
  statuses: { active: 'Actif', pending: 'En attente', disabled: 'Désactivé' },
  landing: {
    title: 'Apprendre à coder, ensemble.',
    subtitle: 'La plateforme des étudiants et des professeurs : exercices Python corrigés automatiquement, suivi en direct, entraide et projets pour la communauté tech haïtienne.',
    cta: 'Commencer gratuitement', ctaLogin: "J'ai déjà un compte",
    f1: 'Parcours structurés', f1d: 'Modules et leçons progressifs, reprise là où vous vous êtes arrêté.',
    f2: 'Exercices Python', f2d: 'Éditeur Monaco, tests visibles, indices et historique de vos soumissions.',
    f3: 'Communauté', f3d: 'Questions, réponses, votes et projets en équipe avec des mentors.',
  },
  auth: {
    loginTitle: 'Connexion', loginSubtitle: 'Heureux de vous revoir.', email: 'Adresse e-mail', password: 'Mot de passe',
    fullName: 'Nom complet', submitLogin: 'Se connecter', submitRegister: 'Créer mon compte',
    registerTitle: 'Créer un compte', registerSubtitle: 'Rejoignez la communauté en tant qu’étudiant.',
    noAccount: 'Pas encore de compte ?', hasAccount: 'Déjà inscrit ?', forgot: 'Mot de passe oublié ?',
    passwordHint: '12 caractères minimum, évitez les mots courants et votre nom.',
    forgotTitle: 'Mot de passe oublié', forgotSubtitle: 'Indiquez votre e-mail : si un compte existe, vous recevrez un lien.',
    forgotSubmit: 'Envoyer le lien', forgotSent: 'Si un compte existe pour cette adresse, un e-mail vient d’être envoyé.',
    resetTitle: 'Nouveau mot de passe', resetSubmit: 'Changer le mot de passe', resetDone: 'Mot de passe modifié. Vous pouvez vous connecter.',
    resetInvalid: 'Lien incomplet. Refaites une demande de réinitialisation.', backToLogin: 'Retour à la connexion',
    newPassword: 'Nouveau mot de passe', currentPassword: 'Mot de passe actuel', changePassword: 'Changer mon mot de passe',
    passwordChanged: 'Mot de passe modifié. Vos autres sessions ont été fermées.',
  },
  validation: {
    required: 'Ce champ est obligatoire.', email: 'Adresse e-mail invalide.', passwordMin: 'Au moins 12 caractères.',
    nameLength: 'Entre 2 et 120 caractères.', bioMax: '500 caractères maximum.',
  },
  dashboard: {
    hello: 'Bonjour {{name}}', studentIntro: 'Voici où vous en êtes dans votre apprentissage.',
    mentorIntro: 'Créez vos exercices, accompagnez vos étudiants et suivez leurs progrès.', adminIntro: 'Vue d’ensemble de la plateforme.',
    comingSoon: 'Bientôt disponible', learning: 'Mes parcours', exercises: 'Exercices', community: 'Communauté',
    projects: 'Projets', mentoring: 'Mes étudiants', reviews: 'Évaluations', manageUsers: 'Gérer les utilisateurs',
    content: 'Contenus pédagogiques', moderation: 'Modération',
  },
  profile: { title: 'Mon profil', bio: 'Bio', language: 'Langue préférée', memberSince: 'Membre depuis le {{date}}' },
  users: {
    title: 'Utilisateurs', search: 'Rechercher un nom ou un e-mail', allRoles: 'Tous les rôles', empty: 'Aucun utilisateur trouvé.',
    role: 'Rôle', status: 'Statut', name: 'Nom', total: '{{count}} utilisateur(s)', previous: 'Précédent', next: 'Suivant',
    updated: 'Utilisateur mis à jour.',
  },
  notFound: { title: 'Page introuvable', back: 'Retour à l’accueil' },
}
export default fr
export type Messages = typeof fr

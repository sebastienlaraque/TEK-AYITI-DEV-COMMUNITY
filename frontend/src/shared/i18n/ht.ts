import type { Messages } from './fr'

const ht: Messages = {
  common: {
    loading: 'N ap chaje…', retry: 'Eseye ankò', save: 'Anrejistre', cancel: 'Anile', saved: 'Chanjman yo anrejistre.',
    unexpected: 'Gen yon pwoblèm ki rive. Eseye ankò.', network: 'Nou pa ka jwenn sèvè a. Verifye koneksyon ou.',
    skipToContent: 'Ale nan kontni an',
  },
  nav: {
    home: 'Akèy', dashboard: 'Tablo bò', profile: 'Pwofil mwen', users: 'Itilizatè', login: 'Konekte', register: 'Kreye yon kont',
    logout: 'Dekonekte', menu: 'Meni', theme: 'Chanje tèm', language: 'Lang', mainNav: 'Navigasyon prensipal',
  },
  roles: { student: 'Etidyan', mentor: 'Pwofesè', admin: 'Administratè' },
  statuses: { active: 'Aktif', pending: 'An atant', disabled: 'Dezaktive' },
  landing: {
    title: 'Aprann kode, ansanm.',
    subtitle: 'Pakou gide, egzèsis Python ki korije nan navigatè a, èd mityèl ak pwojè an ekip pou kominote teknoloji ayisyen an.',
    cta: 'Kòmanse gratis', ctaLogin: 'Mwen gen yon kont deja',
    f1: 'Pakou byen òganize', f1d: 'Modil ak leson pa etap, kontinye kote ou te rete a.',
    f2: 'Egzèsis Python', f2d: 'Editè Monaco, tès vizib, endis ak istwa soumisyon ou yo.',
    f3: 'Kominote', f3d: 'Kesyon, repons, vòt ak pwojè an ekip ak mantò.',
  },
  auth: {
    loginTitle: 'Koneksyon', loginSubtitle: 'Kontan wè ou ankò.', email: 'Adrès imèl', password: 'Modpas', fullName: 'Non konplè',
    submitLogin: 'Konekte', submitRegister: 'Kreye kont mwen', registerTitle: 'Kreye yon kont',
    registerSubtitle: 'Antre nan kominote a kòm etidyan.', noAccount: 'Ou poko gen kont?', hasAccount: 'Ou enskri deja?',
    forgot: 'Ou bliye modpas ou?', passwordHint: 'Omwen 12 karaktè; evite mo ki twò komen ak non ou.',
    forgotTitle: 'Modpas bliye', forgotSubtitle: 'Mete imèl ou: si gen yon kont, w ap resevwa yon lyen.',
    forgotSubmit: 'Voye lyen an', forgotSent: 'Si gen yon kont pou adrès sa a, nou voye yon imèl.',
    resetTitle: 'Nouvo modpas', resetSubmit: 'Chanje modpas la', resetDone: 'Modpas la chanje. Ou ka konekte kounye a.',
    resetInvalid: 'Lyen an pa konplè. Fè yon nouvo demann.', backToLogin: 'Retounen nan koneksyon',
    newPassword: 'Nouvo modpas', currentPassword: 'Modpas aktyèl', changePassword: 'Chanje modpas mwen',
    passwordChanged: 'Modpas la chanje. Lòt sesyon ou yo fèmen.',
  },
  validation: {
    required: 'Ou dwe ranpli chan sa a.', email: 'Adrès imèl la pa bon.', passwordMin: 'Omwen 12 karaktè.',
    nameLength: 'Ant 2 ak 120 karaktè.', bioMax: '500 karaktè pi plis.',
  },
  dashboard: {
    hello: 'Bonjou {{name}}', studentIntro: 'Men kote w ye nan aprantisaj ou.', mentorIntro: 'Akonpaye etidyan ou yo epi swiv pwogrè yo.',
    adminIntro: 'Apèsi sou platfòm nan.', comingSoon: 'Talè konsa', learning: 'Pakou mwen', exercises: 'Egzèsis',
    community: 'Kominote', projects: 'Pwojè', mentoring: 'Etidyan mwen yo', reviews: 'Evalyasyon', manageUsers: 'Jere itilizatè yo',
    content: 'Kontni pedagojik', moderation: 'Moderasyon',
  },
  profile: { title: 'Pwofil mwen', bio: 'Biyografi', language: 'Lang ou prefere', memberSince: 'Manm depi {{date}}' },
  users: {
    title: 'Itilizatè', search: 'Chèche yon non oswa yon imèl', allRoles: 'Tout wòl', empty: 'Pa gen itilizatè.', role: 'Wòl',
    status: 'Estati', name: 'Non', total: '{{count}} itilizatè', previous: 'Anvan', next: 'Apre', updated: 'Itilizatè a mete ajou.',
  },
  notFound: { title: 'Paj la pa egziste', back: 'Retounen nan akèy' },
}
export default ht

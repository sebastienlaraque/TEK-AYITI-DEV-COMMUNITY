import type { Messages } from './fr'

const en: Messages = {
  common: {
    loading: 'Loading…', retry: 'Try again', save: 'Save', cancel: 'Cancel', saved: 'Changes saved.',
    unexpected: 'Something went wrong. Please try again.', network: 'Cannot reach the server. Check your connection.',
    skipToContent: 'Skip to content',
  },
  nav: {
    home: 'Home', dashboard: 'Dashboard', profile: 'My profile', users: 'Users', login: 'Sign in', register: 'Create account',
    logout: 'Sign out', menu: 'Menu', theme: 'Toggle theme', language: 'Language', mainNav: 'Main navigation',
  },
  roles: { student: 'Student', mentor: 'Teacher', admin: 'Administrator' },
  statuses: { active: 'Active', pending: 'Pending', disabled: 'Disabled' },
  landing: {
    title: 'Learn to code, together.',
    subtitle: 'Guided paths, Python exercises graded in your browser, peer support and team projects for the Haitian tech community.',
    cta: 'Start for free', ctaLogin: 'I already have an account',
    f1: 'Structured paths', f1d: 'Progressive modules and lessons; resume where you left off.',
    f2: 'Python exercises', f2d: 'Monaco editor, visible tests, hints and submission history.',
    f3: 'Community', f3d: 'Questions, answers, votes and team projects with mentors.',
  },
  auth: {
    loginTitle: 'Sign in', loginSubtitle: 'Welcome back.', email: 'Email address', password: 'Password', fullName: 'Full name',
    submitLogin: 'Sign in', submitRegister: 'Create my account', registerTitle: 'Create an account',
    registerSubtitle: 'Join the community as a student.', noAccount: 'No account yet?', hasAccount: 'Already registered?',
    forgot: 'Forgot your password?', passwordHint: 'At least 12 characters; avoid common words and your name.',
    forgotTitle: 'Forgot password', forgotSubtitle: 'Enter your email: if an account exists, you will receive a link.',
    forgotSubmit: 'Send link', forgotSent: 'If an account exists for this address, an email has been sent.',
    resetTitle: 'New password', resetSubmit: 'Change password', resetDone: 'Password changed. You can now sign in.',
    resetInvalid: 'Incomplete link. Please request a new reset.', backToLogin: 'Back to sign in',
    newPassword: 'New password', currentPassword: 'Current password', changePassword: 'Change my password',
    passwordChanged: 'Password changed. Your other sessions were signed out.',
  },
  validation: {
    required: 'This field is required.', email: 'Invalid email address.', passwordMin: 'At least 12 characters.',
    nameLength: 'Between 2 and 120 characters.', bioMax: '500 characters maximum.',
  },
  dashboard: {
    hello: 'Hello {{name}}', studentIntro: 'Here is where you stand in your learning.',
    mentorIntro: 'Support your students and follow their progress.', adminIntro: 'Platform overview.',
    comingSoon: 'Coming soon', learning: 'My paths', exercises: 'Exercises', community: 'Community', projects: 'Projects',
    mentoring: 'My students', reviews: 'Reviews', manageUsers: 'Manage users', content: 'Learning content', moderation: 'Moderation',
  },
  profile: { title: 'My profile', bio: 'Bio', language: 'Preferred language', memberSince: 'Member since {{date}}' },
  users: {
    title: 'Users', search: 'Search by name or email', allRoles: 'All roles', empty: 'No users found.', role: 'Role',
    status: 'Status', name: 'Name', total: '{{count}} user(s)', previous: 'Previous', next: 'Next', updated: 'User updated.',
  },
  notFound: { title: 'Page not found', back: 'Back to home' },
}
export default en

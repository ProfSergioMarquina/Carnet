/** Configuration Tailwind (reprise de l'ancien tailwind.config en ligne). */
module.exports = {
  darkMode: 'class',
  // Toutes les classes (y compris celles des gabarits JavaScript) sont écrites
  // en toutes lettres dans index.html : relancer « npm run build:css » après
  // avoir ajouté une classe.
  content: ['./index.html'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      }
    }
  }
};

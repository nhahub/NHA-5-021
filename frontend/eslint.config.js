import js from '@eslint/js';
import globals from 'globals';
import hooks from 'eslint-plugin-react-hooks';
import refresh from 'eslint-plugin-react-refresh';

export default [
  { ignores: ['dist/**', 'playwright-report/**', 'test-results/**', 'playwright-report-live/**', 'test-results-live/**', 'playwright/.cache/**'] },
  js.configs.recommended,
  { files: ['*.config.js', 'tests/**/*.js', 'scripts/**/*.mjs'], languageOptions: { globals: globals.node } },
  { files: ['e2e/**/*.js', 'e2e-live/**/*.js'], languageOptions: { globals: { ...globals.node, ...globals.browser } } },
  {
    files: ['src/**/*.{js,jsx}'],
    languageOptions: {
      globals: globals.browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    plugins: { 'react-hooks': hooks, 'react-refresh': refresh },
    rules: {
      ...hooks.configs.recommended.rules,
      'react-refresh/only-export-components': 'error',
    },
  },
];

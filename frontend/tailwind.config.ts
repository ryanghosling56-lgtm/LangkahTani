import type { Config } from 'tailwindcss'

export default <Config>{
  content: [
    './components/**/*.{js,vue,ts}',
    './layouts/**/*.vue',
    './pages/**/*.vue',
    './composables/**/*.{js,ts}',
    './plugins/**/*.{js,ts}',
    './utils/**/*.{js,ts}',
    './app.vue',
  ],
  theme: {
    extend: {
      colors: {
        forest: {
          50: '#E8F5E9',
          100: '#C8E6C9',
          200: '#A5D6A7',
          300: '#87A96B',
          400: '#66BB6A',
          500: '#0D5C3A',
          600: '#1E4620',
          700: '#1B3B1C',
          800: '#153018',
          900: '#0F2210',
          DEFAULT: '#1E4620',
        },
        sage: {
          DEFAULT: '#87A96B',
          light: '#A3C28A',
          dark: '#6B8A52',
        },
        mint: {
          DEFAULT: '#E8F5E9',
          light: '#F1F8F2',
          dark: '#C8E6C9',
        },
        mustard: {
          50: '#FDF8E7',
          100: '#F9EDC4',
          200: '#F3DB8B',
          300: '#EAC555',
          400: '#E2B33C',
          500: '#C99A22',
          600: '#A67C18',
          DEFAULT: '#E2B33C',
        },
        charcoal: '#1F2937',
        slate: '#6B7280',
        surface: {
          DEFAULT: '#FAFAFA',
          secondary: '#F8F9FA',
        },
      },
      fontFamily: {
        sans: ['Plus Jakarta Sans', 'Inter', 'system-ui', 'sans-serif'],
        display: ['Plus Jakarta Sans', 'Inter', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        xl: '0.75rem',
        '2xl': '1rem',
        '3xl': '1.5rem',
      },
      boxShadow: {
        'eco-sm': '0 1px 2px 0 rgba(30, 70, 32, 0.05)',
        'eco': '0 1px 3px 0 rgba(30, 70, 32, 0.1), 0 1px 2px -1px rgba(30, 70, 32, 0.1)',
        'eco-md': '0 4px 6px -1px rgba(30, 70, 32, 0.1), 0 2px 4px -2px rgba(30, 70, 32, 0.1)',
        'eco-lg': '0 10px 15px -3px rgba(30, 70, 32, 0.1), 0 4px 6px -4px rgba(30, 70, 32, 0.1)',
        'eco-xl': '0 20px 25px -5px rgba(30, 70, 32, 0.1), 0 8px 10px -6px rgba(30, 70, 32, 0.1)',
      },
    },
  },
  plugins: [],
}

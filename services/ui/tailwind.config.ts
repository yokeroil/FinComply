import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: {
          DEFAULT: '#07060F',
          2: '#0D0C1A',
          3: '#12112B',
        },
        violet: {
          DEFAULT: '#7C6BFF',
          dim: '#4A3FCC',
          glow: 'rgba(124,107,255,0.25)',
          subtle: 'rgba(124,107,255,0.12)',
        },
        teal: {
          DEFAULT: '#2DD4BF',
          glow: 'rgba(45,212,191,0.2)',
        },
        rose: { DEFAULT: '#FB7185' },
        amber: { DEFAULT: '#FBB040' },
        signal: {
          text: '#EEEAFF',
          muted: '#A09AB8',
          faint: '#544F6E',
        },
        glass: 'rgba(255,255,255,0.04)',
        'border-subtle': 'rgba(255,255,255,0.08)',
        'border-bright': 'rgba(255,255,255,0.16)',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      backdropBlur: {
        glass: '20px',
      },
      animation: {
        'orb-float': 'orb-float 8s ease-in-out infinite',
        'orb-float-2': 'orb-float 12s ease-in-out infinite reverse',
        'pulse-slow': 'pulse 4s ease-in-out infinite',
        'fade-in': 'fade-in 0.4s ease-out',
      },
      keyframes: {
        'orb-float': {
          '0%, 100%': { transform: 'translate(0, 0) scale(1)' },
          '33%': { transform: 'translate(30px, -20px) scale(1.05)' },
          '66%': { transform: 'translate(-20px, 15px) scale(0.95)' },
        },
        'fade-in': {
          from: { opacity: '0', transform: 'translateY(8px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
      },
    },
  },
  plugins: [],
} satisfies Config

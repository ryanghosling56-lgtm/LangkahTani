/**
 * LangkahTani - App Configuration
 * Centralized app constants and configuration
 */
export function useAppSettings() {
  const config = {
    name: 'LangkahTani',
    description: 'Platform pemandu bertani berbasis AI untuk petani pemula dan urban farmer.',
    url: 'https://langkahtani.web.id',
    theme: {
      colors: {
        forest: {
          primary: '#1E4620',
          secondary: '#0D5C3A',
        },
        sage: '#87A96B',
        mint: '#E8F5E9',
        background: {
          primary: '#FAFAFA',
          secondary: '#F8F9FA',
        },
        text: {
          heading: '#1F2937',
          caption: '#6B7280',
        },
      },
      fonts: {
        display: 'Plus Jakarta Sans',
        body: 'Inter',
      },
    },
  } as const

  return { config }
}

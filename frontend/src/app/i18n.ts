import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import en from '../locales/en/translation.json'
import ko from '../locales/ko/translation.json'
import vi from '../locales/vi/translation.json'
import { useSession } from '../stores/session'

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ko: { translation: ko }, vi: { translation: vi } },
  lng: useSession.getState().language,
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
  returnObjects: true,
})

useSession.subscribe((s, prev) => {
  if (s.language !== prev.language) {
    i18n.changeLanguage(s.language)
    document.documentElement.lang = s.language
  }
})
document.documentElement.lang = useSession.getState().language

export default i18n

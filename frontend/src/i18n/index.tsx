import { createContext, useContext, type ReactNode } from 'react'
import { en, type Dict } from './en'
import { hi } from './hi'

export type Lang = 'en' | 'hi'
export const dictionaries: Record<Lang, Dict> = { en, hi }

const Ctx = createContext<Dict>(en)
export const I18nProvider = ({ lang, children }: { lang: Lang; children: ReactNode }) => <Ctx.Provider value={dictionaries[lang]}>{children}</Ctx.Provider>
export const useT = (): Dict => useContext(Ctx)

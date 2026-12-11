import { useTranslation } from 'react-i18next'
import type { Feedback, MCQ } from '../types'
import { Badge, Markdown } from './ui'

export default function QuizRunner({ questions, answers, setAnswers, feedback }: {
  questions: MCQ[]; answers: (number | null)[]; setAnswers: (a: (number | null)[]) => void; feedback: Feedback[] | null
}) {
  const { t } = useTranslation()
  return (
    <ol className="space-y-4">
      {questions.map((q, i) => {
        const fb = feedback?.[i]
        return (
          <li key={i} className={`card ${fb ? (fb.correct ? 'border-emerald-500/50' : 'border-orange-500/50') : ''}`}>
            <fieldset>
              <legend className="mb-2 flex flex-wrap items-start gap-2 text-sm font-medium text-white">
                <span className="text-cyan-300">{i + 1}.</span><span className="flex-1">{q.question}</span>
                {q.kind === 'calculation' && <Badge tone="green">{t('practice.calc')}</Badge>}
              </legend>
              <div className="grid gap-1.5 sm:grid-cols-2">
                {q.options.map((o, k) => {
                  const chosen = answers[i] === k
                  const isRight = fb && fb.answer_index === k
                  const isWrongChoice = fb && chosen && !fb.correct
                  return (
                    <label key={k} className={`flex cursor-pointer items-start gap-2 rounded-lg border px-3 py-2 text-sm transition
                      ${isRight ? 'border-emerald-400 bg-emerald-500/10' : isWrongChoice ? 'border-orange-400 bg-orange-500/10' : chosen ? 'border-cyan-400 bg-cyan-500/10' : 'border-navy-700 hover:border-navy-600'}
                      ${fb ? 'cursor-default' : ''}`}>
                      <input type="radio" name={`q${i}`} className="mt-0.5 accent-cyan-400" disabled={!!fb} checked={chosen}
                        onChange={() => { const a = [...answers]; a[i] = k; setAnswers(a) }} />
                      <span className="font-semibold text-slate-400">{String.fromCharCode(65 + k)}.</span>
                      <span className="flex-1">{o}</span>
                      {isRight && <span aria-label={t('practice.correct')}>✓</span>}
                      {isWrongChoice && <span aria-label={t('practice.incorrect')}>✕</span>}
                    </label>
                  )
                })}
              </div>
            </fieldset>
            {fb && (
              <div className="mt-3 rounded-lg bg-navy-950/60 p-3 text-sm">
                <div className={fb.correct ? 'font-semibold text-emerald-300' : 'font-semibold text-orange-300'}>{fb.correct ? `✓ ${t('practice.correct')}` : `✕ ${t('practice.incorrect')}`}</div>
                {fb.explanation && <div className="mt-1 text-slate-300"><span className="text-slate-400">{t('practice.explanation')}: </span><Markdown text={fb.explanation} /></div>}
              </div>
            )}
          </li>
        )
      })}
    </ol>
  )
}

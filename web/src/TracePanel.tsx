import type { Trace } from './api'

const percent = (n: number) =>
  n.toLocaleString('pt-BR', { style: 'percent', maximumFractionDigits: 1 })
const money = (n: number) =>
  `US$ ${n.toLocaleString('pt-BR', { minimumFractionDigits: 4, maximumFractionDigits: 4 })}`
const seconds = (n: number) => `${n.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}s`

function Words({ title, words, empty }: { title: string; words: Trace['new']; empty: string }) {
  return (
    <div className="fact">
      <h3>{title}</h3>
      {words.length === 0 && <p className="quiet">{empty}</p>}
      {words.map((w) => (
        <p key={w.word}>
          <span lang="zh-CN">{w.word}</span>{' '}
          <span className="quiet">{w.used ? 'apareceu na cena' : 'não foi usada'}</span>
        </p>
      ))}
    </div>
  )
}

export function TracePanel({ trace }: { trace: Trace }) {
  const { critic } = trace
  const cost = trace.attempts.reduce((sum, a) => sum + a.cost, critic?.cost ?? 0)
  const time = trace.attempts.reduce((sum, a) => sum + a.seconds, critic?.seconds ?? 0)
  return (
    <aside className="trace" aria-label="Bastidores da geração">
      <h2>Bastidores</h2>
      <p className={trace.passed ? 'verdict' : 'verdict failed'}>
        {trace.passed ? 'Aprovada pelo validador' : 'Não passou: a melhor tentativa está na tela'}
      </p>
      <p className="quiet">
        {seconds(time)} · {money(cost)} · {trace.model.split('/').pop()}
      </p>

      <Words title="Palavra nova" words={trace.new} empty="Nenhuma" />
      <Words title="Palavras de revisão" words={trace.review} empty="Você ainda não marcou nenhuma" />

      <h3>Tentativas</h3>
      <ol className="attempts">
        {trace.attempts.map((a, i) => (
          <li key={i} className={a.passed ? 'ok' : 'bad'}>
            <p className="attempt-title">
              {i === 0 ? 'Rascunho' : `Reescrita ${i}`}
              <span className="quiet">{seconds(a.seconds)}</span>
            </p>
            {a.changes.map((c) => (
              <p key={c.after} className="change" lang="zh-CN">
                <del>{c.before}</del>
                <ins>{c.after}</ins>
              </p>
            ))}
            <p>
              Vazamento {percent(a.leak_rate)}
              {a.leaks.length > 0 && <strong lang="zh-CN"> {a.leaks.join(' ')}</strong>}
            </p>
            <p>Palavras novas {percent(a.new_density)}</p>
            {critic?.attempt === i && (
              <div className="review">
                <p className="attempt-title">
                  Revisor de enredo
                  <span className="quiet">{seconds(critic.seconds)}</span>
                </p>
                {critic.issues.length === 0 && <p>Nenhum furo encontrado</p>}
                {critic.issues.map((issue) => (
                  <div key={issue.line} className="change">
                    <p lang="zh-CN">{issue.line}</p>
                    <p className="quiet" lang="en">{issue.problem}</p>
                  </div>
                ))}
              </div>
            )}
          </li>
        ))}
      </ol>
      {trace.error && <p className="problem">A reescrita parou: {trace.error}</p>}
    </aside>
  )
}

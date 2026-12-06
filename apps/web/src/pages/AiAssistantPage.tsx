import { useState, type FormEvent } from 'react';
import { queryAi } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import { StatusBadge } from '../components/StatusBadge';
import type { AiAnswer } from '../types';

const PRESETS = [
  'PCB 제어보드 관련 품목과 설계문서 근거를 요약해줘',
  'DRAWING 분류 문서와 리비전 현황을 찾아줘',
  '최근 변경 영향 대상 품목 검색 근거를 정리해줘',
];

export function AiAssistantPage({ navigate }: { navigate: (path: string) => void }) {
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState<AiAnswer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const runQuery = async (text: string) => {
    const trimmed = text.trim();
    if (trimmed.length < 2) return;
    setLoading(true);
    setError(null);
    try {
      setResult(await queryAi(trimmed));
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'AI 질의를 처리하지 못했습니다.');
    } finally {
      setLoading(false);
    }
  };

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void runQuery(question);
  };

  const statusTone = result?.status === 'answered' ? 'success' : result?.status === 'withheld' ? 'warning' : 'neutral';

  return <>
    <div className="page-heading">
      <div>
        <p className="eyebrow">ON-PREMISE AI ASSISTANT</p>
        <h1>AI 도우미</h1>
        <p>호출자의 사업장·프로젝트 ACL 범위 안에서만 근거를 인용해 조회·요약·영향분석 초안을 제공합니다.</p>
      </div>
    </div>

    <section className="panel" style={{ marginBottom: '1rem' }}>
      <p className="footnotes">안전 경계: AI는 조회·요약·영향분석 초안만 제공하며 승인·릴리스·통제 데이터 변경 및 외부 API 호출을 수행하지 않습니다.</p>
      <form className="filter-bar" onSubmit={onSubmit} style={{ marginTop: '0.75rem' }}>
        <input
          aria-label="AI 질의 입력"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="품목번호, 도면, 분류 등으로 근거 기반 질의를 입력하세요"
          required
        />
        <button className="button button--primary" disabled={loading || question.trim().length < 2} type="submit">
          {loading ? '분석 중…' : '근거 질의'}
        </button>
      </form>
      <div className="filter-bar" style={{ marginTop: '0.5rem' }}>
        {PRESETS.map((preset) => (
          <button key={preset} className="button button--quiet" type="button" onClick={() => { setQuestion(preset); void runQuery(preset); }}>
            {preset}
          </button>
        ))}
      </div>
    </section>

    {error && <ErrorNotice message={error} />}

    {result && (
      <section className="panel list-workspace">
        <div className="panel__heading">
          <div>
            <p className="eyebrow">GROUNDED ANSWER</p>
            <h2>응답 및 근거 인용</h2>
          </div>
          <StatusBadge label={`${result.status} · 신뢰도 ${Math.round(result.confidence * 100)}%`} tone={statusTone} />
        </div>
        <p style={{ marginBottom: '1rem' }}>{result.answer}</p>
        <p className="footnotes">모델: {result.model_version} · Correlation ID: <code>{result.correlation_id}</code></p>
        <div className="table-wrap" style={{ marginTop: '1rem' }}>
          <table>
            <thead><tr><th>유형</th><th>번호</th><th>명칭</th><th>분류</th></tr></thead>
            <tbody>
              {result.citations.length === 0 && (
                <tr><td colSpan={4} className="table-state">인용된 근거 레코드가 없습니다.</td></tr>
              )}
              {result.citations.map((item) => (
                <tr key={`${item.object_type}-${item.id}`}>
                  <td>{item.object_type === 'PartMaster' ? '품목' : '문서'}</td>
                  <td>
                    <button
                      className="table-link"
                      type="button"
                      onClick={() => navigate(item.object_type === 'PartMaster' ? `/products/${item.id}` : `/search?q=${encodeURIComponent(item.number)}`)}
                    >
                      {item.number}
                    </button>
                  </td>
                  <td>{item.title}</td>
                  <td>{item.classification ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    )}
  </>;
}

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { suggestRecords } from '../api';
import type { SuggestItem } from '../types';

export function GlobalSearchBox({ navigate }: { navigate: (path: string) => void }) {
  const [query, setQuery] = useState('');
  const [suggestions, setSuggestions] = useState<SuggestItem[]>([]);
  const [focused, setFocused] = useState(false);
  const [active, setActive] = useState(-1);
  const skipFetch = useRef(false);
  useEffect(() => {
    setActive(-1);
    if (skipFetch.current) { skipFetch.current = false; return; }
    if (query.trim().length < 2) { setSuggestions([]); return; }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      suggestRecords(query.trim(), controller.signal)
        .then((result) => setSuggestions(result.items))
        .catch((reason: unknown) => {
          if (!(reason instanceof Error && reason.name === 'AbortError')) setSuggestions([]);
        });
    }, 220);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [query]);
  const open = focused && suggestions.length > 0;
  const choose = (item: SuggestItem) => {
    skipFetch.current = true;
    setQuery(item.number);
    setSuggestions([]);
    navigate(item.object_type === 'PartMaster' ? `/products/${item.id}` : `/search?q=${encodeURIComponent(item.number)}`);
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (open && active >= 0) { choose(suggestions[active]); return; }
    if (query.trim().length >= 2) navigate(`/search?q=${encodeURIComponent(query.trim())}`);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Escape') { setSuggestions([]); return; }
    if (!open || (event.key !== 'ArrowDown' && event.key !== 'ArrowUp')) return;
    event.preventDefault();
    const step = event.key === 'ArrowDown' ? 1 : -1;
    setActive((index) => (index < 0 ? (step > 0 ? 0 : suggestions.length - 1) : (index + step + suggestions.length) % suggestions.length));
  };
  return <div className="global-search-wrap">
    <form className="global-search" onSubmit={submit}>
      <span aria-hidden="true">⌕</span>
      <input aria-label="통합검색" role="combobox" aria-expanded={open} aria-controls="global-search-list" aria-autocomplete="list" aria-activedescendant={open && active >= 0 ? `global-search-option-${active}` : undefined} value={query} onFocus={() => setFocused(true)} onBlur={() => window.setTimeout(() => setFocused(false), 150)} onChange={(event) => setQuery(event.target.value)} onKeyDown={onKeyDown} placeholder="품목번호, 명칭, 문서 검색" />
      <kbd>Enter</kbd>
    </form>
    {open && <div className="search-suggestions" id="global-search-list" role="listbox">{suggestions.map((item, index) => <button key={`${item.object_type}-${item.id}`} id={`global-search-option-${index}`} type="button" role="option" aria-selected={index === active} className={index === active ? 'is-active' : undefined} onMouseDown={() => choose(item)}><span>{item.object_type === 'PartMaster' ? '품목' : '문서'}</span><strong>{item.number}</strong><small>{item.title}</small></button>)}</div>}
  </div>;
}

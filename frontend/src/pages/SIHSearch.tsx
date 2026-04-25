import { useState, useEffect, useCallback } from 'react';
import {
  Search as SearchIcon, Cpu, Zap, Filter, ChevronDown, ChevronUp,
  Tag, Building2, Calendar, X, Sparkles, Database, BarChart3,
  Loader2, AlertCircle, CheckCircle2, Brain, Layers,
} from 'lucide-react';
import './SIHSearch.css';

const API_BASE = 'http://localhost:8000';

const SKILL_SUGGESTIONS = [
  'Machine Learning', 'Deep Learning', 'Computer Vision', 'NLP',
  'IoT', 'Sensor Integration', 'Embedded Systems', 'Robotics',
  'Big Data Analytics', 'Data Science', 'Cloud Computing',
  'Full Stack', 'Web Development', 'Mobile App Development',
  'Blockchain', 'Cybersecurity', 'AR/VR',
  'Agriculture', 'Healthcare', 'Education', 'Transportation',
  'Precision Agriculture', 'Drone Technology', 'Autonomous Systems',
  'Mechanical Engineering', 'Manufacturing', '3D Printing',
  'Renewable Energy', 'Water Management', 'Smart Cities',
  'GIS/Remote Sensing', 'Image Processing',
];

interface SearchResult {
  ps_number: string; title: string; description: string; category: string;
  theme: string; organization: string; ideas_count: string; deadline: string;
  match_score: number; skills_matched: string[]; skill_scores: Record<string, number>;
  coverage: number; explanation: string;
}
interface SearchResponse {
  query: string; parsed_skills: string[]; results: SearchResult[]; total_in_db: number;
}
interface Stats {
  total_problems: number; themes: Record<string, number>;
  categories: Record<string, number>; organizations: number;
}

export const SIHSearch = () => {
  const [query, setQuery] = useState('');
  const [selectedSkills, setSelectedSkills] = useState<string[]>([]);
  const [showSkillDropdown, setShowSkillDropdown] = useState(false);
  const [results, setResults] = useState<SearchResult[]>([]);
  const [parsedSkills, setParsedSkills] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedCard, setExpandedCard] = useState<string | null>(null);
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [themeFilter, setThemeFilter] = useState('All');
  const [themes, setThemes] = useState<string[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [hasSearched, setHasSearched] = useState(false);
  const [apiStatus, setApiStatus] = useState<'checking'|'online'|'offline'>('checking');

  useEffect(() => {
    const check = async () => {
      try {
        const r = await fetch(`${API_BASE}/api/health`);
        if (r.ok) {
          setApiStatus('online');
          const [tr, sr] = await Promise.all([
            fetch(`${API_BASE}/api/themes`), fetch(`${API_BASE}/api/stats`)
          ]);
          if (tr.ok) setThemes((await tr.json()).themes);
          if (sr.ok) setStats(await sr.json());
        } else setApiStatus('offline');
      } catch { setApiStatus('offline'); }
    };
    check();
  }, []);

  const handleSearch = useCallback(async () => {
    const sq = selectedSkills.length > 0
      ? selectedSkills.join(', ') + (query ? `, ${query}` : '') : query;
    if (!sq.trim()) return;
    setIsLoading(true); setError(null); setHasSearched(true);
    try {
      const r = await fetch(`${API_BASE}/api/search`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: sq, n_results: 20,
          category: categoryFilter !== 'All' ? categoryFilter : null,
          theme: themeFilter !== 'All' ? themeFilter : null }),
      });
      if (!r.ok) throw new Error(`API error: ${r.status}`);
      const data: SearchResponse = await r.json();
      setResults(data.results); setParsedSkills(data.parsed_skills);
    } catch (err: unknown) {
      setError(`Search failed: ${err instanceof Error ? err.message : 'Unknown'}. Is backend running?`);
    } finally { setIsLoading(false); }
  }, [query, selectedSkills, categoryFilter, themeFilter]);

  const handleSubmit = (e: React.FormEvent) => { e.preventDefault(); handleSearch(); };
  const toggleSkill = (s: string) => setSelectedSkills(p => p.includes(s) ? p.filter(x=>x!==s) : [...p, s]);
  const removeSkill = (s: string) => setSelectedSkills(p => p.filter(x=>x!==s));

  const getScoreColor = (s: number) => s >= 80 ? 'var(--score-high)' : s >= 60 ? 'var(--score-medium)' : 'var(--score-low)';
  const getScoreLabel = (s: number) => s >= 80 ? 'Excellent' : s >= 60 ? 'Good' : s >= 40 ? 'Partial' : 'Weak';

  return (
    <div className="sih-search-page">
      <div className="sih-hero">
        <div className="sih-hero-bg" />
        <div className="sih-hero-content">
          <div className="sih-hero-badge"><Brain size={16} /><span>Agentic RAG-Powered Search</span></div>
          <h1 className="sih-hero-title">SIH Problem Statement Finder</h1>
          <p className="sih-hero-subtitle">
            Search {stats?.total_problems || 271} SIH 2025 problem statements using AI-powered semantic search.
            Enter your skills and find the perfect problem statements for your team.
          </p>
          <div className={`api-status ${apiStatus}`}>
            {apiStatus === 'checking' && <Loader2 size={14} className="spin" />}
            {apiStatus === 'online' && <CheckCircle2 size={14} />}
            {apiStatus === 'offline' && <AlertCircle size={14} />}
            <span>
              {apiStatus === 'checking' && 'Connecting to RAG engine...'}
              {apiStatus === 'online' && `RAG Engine Online • ${stats?.total_problems || 0} PS indexed`}
              {apiStatus === 'offline' && 'RAG Engine Offline — Start the backend server'}
            </span>
          </div>
        </div>
      </div>

      <div className="sih-container">
        {stats && (
          <div className="stats-bar">
            <div className="stat-item"><Database size={18} /><div><span className="stat-value">{stats.total_problems}</span><span className="stat-label">Problem Statements</span></div></div>
            <div className="stat-item"><Layers size={18} /><div><span className="stat-value">{Object.keys(stats.themes).length}</span><span className="stat-label">Themes</span></div></div>
            <div className="stat-item"><Building2 size={18} /><div><span className="stat-value">{stats.organizations}</span><span className="stat-label">Organizations</span></div></div>
            <div className="stat-item"><BarChart3 size={18} /><div><span className="stat-value">{stats.categories['Software']||0}/{stats.categories['Hardware']||0}</span><span className="stat-label">Software / Hardware</span></div></div>
          </div>
        )}

        <div className="search-section">
          {selectedSkills.length > 0 && (
            <div className="selected-skills">
              <span className="skills-label"><Tag size={14} /> Selected Skills:</span>
              <div className="skill-chips">
                {selectedSkills.map(s => (
                  <span key={s} className="skill-chip active">{s}
                    <button onClick={() => removeSkill(s)} className="chip-remove"><X size={12} /></button>
                  </span>
                ))}
              </div>
            </div>
          )}
          <form onSubmit={handleSubmit} className="search-form">
            <div className="search-input-wrapper">
              <SearchIcon size={20} className="search-icon" />
              <input type="text" value={query} onChange={e => setQuery(e.target.value)}
                placeholder="Describe your skills... e.g., 'IoT + ML for smart agriculture'"
                className="search-input" disabled={apiStatus === 'offline'} />
              <button type="submit" className="search-btn"
                disabled={isLoading || apiStatus === 'offline' || (!query.trim() && selectedSkills.length === 0)}>
                {isLoading ? <Loader2 size={18} className="spin" /> : <><Sparkles size={16} /><span>Search</span></>}
              </button>
            </div>
          </form>
          <div className="skill-selector">
            <button className="skill-toggle-btn" onClick={() => setShowSkillDropdown(!showSkillDropdown)}>
              <Cpu size={16} /><span>Browse Skills</span>{showSkillDropdown ? <ChevronUp size={16}/> : <ChevronDown size={16}/>}
            </button>
            {showSkillDropdown && (
              <div className="skill-grid">
                {SKILL_SUGGESTIONS.map(s => (
                  <button key={s} className={`skill-chip ${selectedSkills.includes(s)?'active':''}`}
                    onClick={() => toggleSkill(s)}>{s}</button>
                ))}
              </div>
            )}
          </div>
          <div className="filters-row">
            <div className="filter-item"><Filter size={14} />
              <select value={categoryFilter} onChange={e=>setCategoryFilter(e.target.value)} className="filter-select">
                <option value="All">All Categories</option><option value="Software">Software</option><option value="Hardware">Hardware</option>
              </select>
            </div>
            <div className="filter-item"><Tag size={14} />
              <select value={themeFilter} onChange={e=>setThemeFilter(e.target.value)} className="filter-select">
                <option value="All">All Themes</option>
                {themes.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
          </div>
        </div>

        {parsedSkills.length > 0 && (
          <div className="parsed-skills-banner"><Brain size={16} />
            <span>AI parsed {parsedSkills.length} skill(s):</span>
            <div className="parsed-chips">{parsedSkills.map(s => <span key={s} className="parsed-chip">{s}</span>)}</div>
          </div>
        )}

        {error && <div className="error-banner"><AlertCircle size={18} /><span>{error}</span></div>}

        {isLoading && (
          <div className="loading-state"><Loader2 size={32} className="spin" />
            <p>Searching across {stats?.total_problems||271} problem statements...</p>
            <p className="loading-sub">Agent is parsing skills, running multi-vector search, and ranking results</p>
          </div>
        )}

        {!isLoading && hasSearched && results.length === 0 && (
          <div className="empty-state"><SearchIcon size={48} /><h3>No matches found</h3><p>Try different skills</p></div>
        )}

        {!isLoading && results.length > 0 && (
          <div className="results-section">
            <div className="results-header">
              <h2><Zap size={20} />{results.length} Matching Problem Statements</h2>
              <span className="results-sort">Ranked by skill coverage & semantic relevance</span>
            </div>
            <div className="results-grid">
              {results.map((r, i) => (
                <div key={r.ps_number} className={`result-card ${expandedCard===r.ps_number?'expanded':''}`}
                  style={{ animationDelay: `${i*0.05}s` }}>
                  <div className="result-card-header">
                    <div className="result-rank">#{i+1}</div>
                    <div className="result-score-badge" style={{ '--score-color': getScoreColor(r.match_score) } as React.CSSProperties}>
                      <span className="score-value">{r.match_score}%</span>
                      <span className="score-label">{getScoreLabel(r.match_score)}</span>
                    </div>
                  </div>
                  <div className="result-title-area">
                    <span className="result-ps-number">{r.ps_number}</span>
                    <h3 className="result-title">{r.title}</h3>
                  </div>
                  <div className="result-meta">
                    <span className={`meta-tag category ${r.category.toLowerCase()}`}><Cpu size={12}/>{r.category}</span>
                    <span className="meta-tag theme"><Tag size={12}/>{r.theme}</span>
                    <span className="meta-tag org"><Building2 size={12}/>{r.organization.length>40?r.organization.slice(0,40)+'...':r.organization}</span>
                  </div>
                  <div className="matched-skills">
                    <span className="matched-label">Skills matched ({r.skills_matched.length}):</span>
                    <div className="matched-chips">
                      {r.skills_matched.map(s => (
                        <span key={s} className="matched-chip"><CheckCircle2 size={10}/>{s}
                          {r.skill_scores[s] && <span className="chip-score">{(r.skill_scores[s]*100).toFixed(0)}%</span>}
                        </span>
                      ))}
                    </div>
                  </div>
                  {r.explanation && <div className="ai-explanation"><Sparkles size={14}/><p>{r.explanation}</p></div>}
                  <button className="expand-btn" onClick={()=>setExpandedCard(expandedCard===r.ps_number?null:r.ps_number)}>
                    {expandedCard===r.ps_number ? <><ChevronUp size={14}/>Less</> : <><ChevronDown size={14}/>Full Description</>}
                  </button>
                  {expandedCard===r.ps_number && (
                    <div className="expanded-content">
                      <div className="description-full"><h4>Full Description</h4><p>{r.description}</p></div>
                      <div className="extra-meta">
                        <div className="extra-item"><Calendar size={14}/><span>Deadline: {r.deadline}</span></div>
                        <div className="extra-item"><BarChart3 size={14}/><span>Ideas: {r.ideas_count}</span></div>
                        <div className="extra-item"><Layers size={14}/><span>Coverage: {r.coverage}%</span></div>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {!hasSearched && !isLoading && (
          <div className="welcome-state">
            <div className="welcome-illustration"><Brain size={64}/></div>
            <h2>How it works</h2>
            <div className="steps-grid">
              <div className="step-card"><div className="step-number">1</div><h3>Enter Skills</h3><p>Type or select your team's technical skills</p></div>
              <div className="step-card"><div className="step-number">2</div><h3>AI Parses</h3><p>Agent extracts and understands your skill set</p></div>
              <div className="step-card"><div className="step-number">3</div><h3>Multi-Search</h3><p>Each skill searched independently, results merged</p></div>
              <div className="step-card"><div className="step-number">4</div><h3>Ranked Results</h3><p>PS matching most skills rank highest with explanations</p></div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

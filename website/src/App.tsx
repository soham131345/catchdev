import { useEffect, useState } from 'react'
import { ArrowDown, ArrowUpRight, Check, ChevronDown, Clipboard, Github, Menu, ShieldCheck, X } from 'lucide-react'
import RevisionScene from './RevisionScene'
import Lottie from './Lottie'
import './App.css'

const GITHUB = 'https://github.com/soham131345/catchdev'
const states = [
  { name: 'NEW', detail: 'Introduced by this change', tone: 'coral' },
  { name: 'PRE_EXISTING', detail: 'Already broken at base', tone: 'amber' },
  { name: 'CHANGED', detail: 'Same subject, different failure', tone: 'coral' },
  { name: 'RESOLVED', detail: 'Fixed in the current work', tone: 'mint' },
  { name: 'FLAKY', detail: 'A failed attempt is never erased', tone: 'violet' },
  { name: 'UNKNOWN', detail: 'Insufficient evidence is not a pass', tone: 'blue' },
]

function CopyCommand({ children }: { children: string }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(children)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1800)
    } catch {
      const area = document.createElement('textarea')
      area.value = children
      document.body.appendChild(area)
      area.select()
      document.execCommand('copy')
      area.remove()
      setCopied(true)
    }
  }
  return <button className="command" onClick={copy} aria-label={`Copy command: ${children}`}>
    <span><i>$</i> {children}</span>{copied ? <Check size={18} /> : <Clipboard size={18} />}
    <span className="sr-only" aria-live="polite">{copied ? 'Copied' : ''}</span>
  </button>
}

function App() {
  const [menu, setMenu] = useState(false)
  const [openFaq, setOpenFaq] = useState(0)
  const [selectedState, setSelectedState] = useState('NEW')
  useEffect(() => {
    if ('serviceWorker' in navigator && import.meta.env.PROD) navigator.serviceWorker.register('./sw.js').catch(() => undefined)
  }, [])
  const faqs = [
    ['Does CatchDev replace my test runner?', 'No. It runs the tools you already trust: pytest, JUnit producers, SARIF scanners, migration checks, builds, or arbitrary commands. Then compares their evidence.'],
    ['Is a green retry treated as a pass?', 'No. If an earlier current attempt failed and a retry passed, the result is FLAKY and every attempt remains in the evidence.'],
    ['Does an AI decide whether my code is safe?', 'No. Deterministic adapters, fingerprints, comparisons, and policy determine the result. No model can rewrite observations to obtain green.'],
    ['Does it work with uncommitted changes?', 'Yes. The current snapshot includes tracked modifications, deletions, and non-ignored untracked files. Your working tree is never checked out, reset, staged, or cleaned.'],
    ['Is the evidence cryptographically signed?', 'Optional Ed25519 signatures authenticate exact evidence bytes. Unsigned evidence remains clearly labeled. A signature still does not prove producer trust or sufficient tests. Raw logs stay local unless you explicitly upload them.'],
  ]
  return <>
    <header className="nav">
      <a className="brand" href="#top" aria-label="CatchDev home"><span className="brand-mark"><i /><i /></span>CatchDev</a>
      <nav className={menu ? 'nav-links open' : 'nav-links'} aria-label="Main navigation">
        <a href="#proof" onClick={() => setMenu(false)}>Proof</a>
        <a href="#how" onClick={() => setMenu(false)}>How it works</a>
        <a href="#evidence" onClick={() => setMenu(false)}>Evidence</a>
        <a href="#start" onClick={() => setMenu(false)}>Start</a>
      </nav>
      <a className="nav-github" href={GITHUB} target="_blank" rel="noreferrer"><Github size={18} /> GitHub <ArrowUpRight size={15} /></a>
      <button className="menu-button" onClick={() => setMenu(!menu)} aria-expanded={menu} aria-label="Toggle navigation">{menu ? <X /> : <Menu />}</button>
    </header>

    <main id="top">
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow">Open source differential verification <span className="version-label">v0.3</span></div>
          <h1>Know what<br /><em>you</em> broke.</h1>
          <p className="hero-lede">Run every check against base and current. Let an agent propose a scoped repair. Accept it only when deterministic execution proves the result.</p>
          <div className="hero-actions">
            <a className="button primary" href="#start">Run your first diff <ArrowDown size={17} /></a>
            <a className="button text-button" href={GITHUB} target="_blank" rel="noreferrer">Explore the engine <ArrowUpRight size={17} /></a>
          </div>
          <div className="hero-note"><ShieldCheck size={17} /> Deterministic. Local first. No LLM verdicts.</div>
        </div>
        <div className="hero-art">
          <RevisionScene />
          <div className="scene-label top"><span>BASE</span><b>known state</b></div>
          <div className="scene-label bottom">NEW <b>introduced now</b></div>
          <div className="scene-caption">TWO REVISIONS. ONE DEFENSIBLE ANSWER.</div>
        </div>
        <div className="hero-index">01 / VERIFY THE DIFFERENCE</div>
      </section>

      <section className="manifesto" id="proof">
        <p className="section-kicker">THE FALSE GREEN PROBLEM</p>
        <h2>Ordinary CI says <span>“2 failures.”</span><br />CatchDev says <span className="mint-text">“1 was already broken.”</span></h2>
        <div className="state-explorer">
          <div className="state-list" aria-label="Outcome states">
            {states.map(state => <button key={state.name} className={selectedState === state.name ? `state-pill ${state.tone} active` : `state-pill ${state.tone}`} onClick={() => setSelectedState(state.name)}>{state.name}</button>)}
          </div>
          <div className="state-detail" aria-live="polite">
            <span>OUTCOME / {String(states.findIndex(s => s.name === selectedState) + 1).padStart(2, '0')}</span>
            <strong>{selectedState}</strong>
            <p>{states.find(s => s.name === selectedState)?.detail}</p>
          </div>
        </div>
      </section>

      <section className="terminal-section">
        <div className="section-heading split-heading">
          <div><p className="section-kicker">WATCH THE EVIDENCE FORM</p><h2>One command.<br />The whole story.</h2></div>
          <p>Real base/current execution. Stable failure fingerprints. Environment comparability. Explicit exit codes. Nothing hidden behind a green checkmark.</p>
        </div>
        <div className="terminal-frame">
          <div className="terminal-top"><span><i /><i /><i /></span><b>payments service <span>catch verify</span></b><em>LIVE DEMO</em></div>
          <img src="./catchdev-terminal-demo.gif" alt="Terminal demonstration showing inherited and newly introduced failures, a SARIF finding, FAIL exit 1, and valid evidence" />
        </div>
        <div className="terminal-caption"><span>16.5 seconds</span><span>JUnit + SARIF</span><span>No network required</span><span>Reproducible from source</span></div>
      </section>

      <section className="how" id="how">
        <p className="section-kicker">UNDER THE SURFACE</p>
        <h2>A verification instrument,<br />not another test runner.</h2>
        <div className="flow-visual"><Lottie path="./lottie/checks-flow.json" label="Lottie animation of a verification signal moving through a sequence of checks" /></div>
        <div className="steps">
          {[
            ['01', 'Snapshot', 'A detached base worktree and an isolated current snapshot. Uncommitted work stays included.'],
            ['02', 'Execute', 'Your commands run independently with setup, timeouts, logs, retries, and environment records.'],
            ['03', 'Normalize', 'Process, generic JSON, JUnit, and SARIF become common observations with stable identities.'],
            ['04', 'Decide', 'Policy separates NEW from PRE_EXISTING and fails closed on missing or uncertain evidence.'],
          ].map(([number, title, text]) => <article className="step" key={number}><span>{number}</span><h3>{title}</h3><p>{text}</p></article>)}
        </div>
      </section>

      <section className="how" id="repair">
        <p className="section-kicker">AI PROPOSES. EVERY CHECK DECIDES.</p>
        <h2>A repair loop<br />that cannot grade itself.</h2>
        <div className="steps">
          {[
            ['01', 'Propose', 'Use your existing agent, local Ollama, Gemini, Anthropic, or an OpenAI-compatible provider.'],
            ['02', 'Constrain', 'Schemas, citations, redaction, path rules, approval, and three attempts bound every proposal.'],
            ['03', 'Execute', 'CatchDev applies only an approved unified diff and creates a fresh current snapshot.'],
            ['04', 'Prove', 'The deterministic verdict closes the loop. AI explanations and reviews remain separate artifacts.'],
          ].map(([number, title, text]) => <article className="step" key={number}><span>{number}</span><h3>{title}</h3><p>{text}</p></article>)}
        </div>
      </section>

      <section className="evidence" id="evidence">
        <div className="evidence-art"><Lottie path="./lottie/evidence-pulse.json" label="Lottie animation of a evidence style hexagon emitting a verification pulse" /><div className="evidence-orbit">catchdev.evidence.v0</div></div>
        <div className="evidence-copy">
          <p className="section-kicker">EVIDENCE YOU CAN INTERROGATE</p>
          <h2>Not just a verdict.<br />A receipt you can replay.</h2>
          <p>Every run preserves commands, attempts, outcomes, fingerprints, environment fingerprints, and policy reasons. Validate its structure. Explain the decision. Replay policy offline without executing commands stored in the evidence.</p>
          <ul className="check-list"><li><Check /> Versioned JSON Schema</li><li><Check /> Whole content digest</li><li><Check /> Bound, expiring exceptions</li><li><Check /> Secret safe environment hashes</li></ul>
          <p className="fine-print">Unsigned by design. A digest is not a signature. Review raw logs before sharing.</p>
        </div>
      </section>

      <section className="capabilities">
        <div className="section-heading split-heading"><div><p className="section-kicker">BRING YOUR OWN CHECKS</p><h2>Your stack stays<br />your stack.</h2></div><p>CatchDev does not pretend to deeply understand every language. It gives specialist tools a shared evidence and enforcement layer.</p></div>
        <div className="adapter-table">
          {[
            ['PROCESS', 'Any shell command', 'Exit codes and generic JSON findings'],
            ['JUNIT', 'Pytest and other JUnit producers', 'Cases, failures, skips, and durations'],
            ['SARIF', 'Security and static-analysis tools', 'Rules, locations, and partial fingerprints'],
            ['ACTION', 'GitHub pull requests', 'Artifacts, sticky comment, and commit status'],
          ].map(([name, tool, output]) => <div className="adapter-row" key={name}><strong>{name}</strong><span>{tool}</span><span>{output}</span><ArrowUpRight /></div>)}
        </div>
      </section>

      <section className="start" id="start">
        <p className="section-kicker">FROM ZERO TO YOUR FIRST DIFF</p>
        <h2>Start with what<br />you already run.</h2>
        <div className="install-grid">
          <div><span>01 / INSTALL</span><CopyCommand>pip install catchdev</CopyCommand></div>
          <div><span>02 / CONFIGURE</span><CopyCommand>catch init</CopyCommand></div>
          <div><span>03 / VERIFY</span><CopyCommand>catch verify --base origin/main</CopyCommand></div>
        </div>
        <p className="start-note">Python 3.9+ and Git. Linux and macOS support targets</p>
        <div className="project-badges" aria-label="Project publication and skill badges">
          <a href="https://doi.org/10.5281/zenodo.24900373" target="_blank" rel="noreferrer" aria-label="CatchDev archive on Zenodo">
            <img src="https://zenodo.org/badge/DOI/10.5281/zenodo.24900373.svg" alt="CatchDev DOI 10.5281/zenodo.24900373" />
          </a>
          <a href="https://www.agensi.io/skills/catch-what-did-your-ai-agent-just-break" target="_blank" rel="noreferrer" aria-label="Catch skill version 0.1.2 on Agensi">
            <img src="https://img.shields.io/badge/Agensi_Catch_Skill-0.1.2-8F63DD" alt="Agensi Catch Skill 0.1.2" />
          </a>
        </div>
      </section>

      <section className="principles">
        <div><p className="section-kicker">THE ENGINEERING CONTRACT</p><h2>Trust is a<br />product feature.</h2></div>
        <div className="principle-list">
          <article><span>01</span><h3>No false green.</h3><p>Empty suites, missing reports, unavailable commands, and incomplete comparisons never silently pass.</p></article>
          <article><span>02</span><h3>No hidden retries.</h3><p>A green retry after a failure becomes FLAKY, with all attempts preserved.</p></article>
          <article><span>03</span><h3>No working tree surgery.</h3><p>CatchDev never resets, cleans, stages, checks out, or commits your source working tree.</p></article>
          <article><span>04</span><h3>No fake enterprise claims.</h3><p>SQLite history, policy, exceptions, signatures, and an optional OIDC team API are implemented foundations. Production SaaS, SAML, and SCIM remain future work.</p></article>
        </div>
      </section>

      <section className="faq">
        <p className="section-kicker">BEFORE YOU ASK</p><h2>Straight answers.</h2>
        <div className="faq-list">{faqs.map(([question, answer], index) => <article className={openFaq === index ? 'faq-item open' : 'faq-item'} key={question}><button onClick={() => setOpenFaq(openFaq === index ? -1 : index)} aria-expanded={openFaq === index}><span>{question}</span><ChevronDown /></button><div className="faq-answer"><p>{answer}</p></div></article>)}</div>
      </section>

      <section className="final-cta">
        <div className="cta-orbit" />
        <p className="section-kicker">ONE DIFF. EVERY CHECK.</p>
        <h2>Stop guessing<br />which red is yours.</h2>
        <a className="button primary light" href={GITHUB} target="_blank" rel="noreferrer"><Github size={18} /> Build with CatchDev <ArrowUpRight size={18} /></a>
      </section>
    </main>
    <footer><a className="brand" href="#top"><span className="brand-mark"><i /><i /></span>CatchDev</a><p>Open source differential verification.<br />MIT licensed. Built by Soham</p><div><a href={GITHUB}>GitHub</a><a href={`${GITHUB}#reproducible-demo-and-documentation`}>Documentation</a><a href={`${GITHUB}/security/policy`}>Security</a></div><span>© 2026 CatchDev</span></footer>
  </>
}

export default App

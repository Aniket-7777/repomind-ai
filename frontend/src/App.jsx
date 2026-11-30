
import { useEffect, useState } from 'react'
import {
  Code2,
  Database,
  Server,
  GitBranch,
  BrainCircuit,
  Activity
} from 'lucide-react'

const API = import.meta.env.VITE_API_BASE_URL

function App() {
  const [backendStatus, setBackendStatus] = useState('Checking...')
  const [databaseStatus, setDatabaseStatus] = useState('Not configured')
  const [error, setError] = useState('')

  useEffect(() => {
    async function checkBackend() {
      try {
        const response = await fetch(`${API}/health`)

        if (!response.ok) {
          throw new Error('Backend request failed')
        }

        const data = await response.json()

        setBackendStatus(data.status)

        setDatabaseStatus(
          data.database_configured
            ? 'Configured'
            : 'Not configured'
        )

      } catch (err) {
        setBackendStatus('Offline')
        setError(err.message)
      }
    }

    checkBackend()
  }, [])

  const modules = [
    {
      name: 'Repository Intelligence',
      description: 'Understand complete code repositories',
      icon: GitBranch
    },
    {
      name: 'Semantic Search',
      description: 'Search code using natural language',
      icon: BrainCircuit
    },
    {
      name: 'Knowledge Graph',
      description: 'Connect functions and dependencies',
      icon: Code2
    },
    {
      name: 'Vector Database',
      description: 'Store and retrieve code embeddings',
      icon: Database
    }
  ]

  return (
    <main style={styles.page}>
      <nav style={styles.nav}>
        <h2><Code2 size={25} /> RepoMind AI</h2>
        <span>Developer Intelligence Platform</span>
      </nav>

      <section style={styles.hero}>
        <span style={styles.tag}>AI POWERED DEVELOPMENT</span>

        <h1>
          Understand your entire<br></br>
          <br />
          <span style={styles.highlight}>codebase with AI.</span>
        </h1>

        <p>
          Connect your GitHub repositories, explore code
          relationships and ask intelligent questions
          about your software projects.
        </p>
      </section>

      <section style={styles.status}>
        <h3><Activity size={20} /> System Status</h3>

        <div style={styles.statusRow}>
          <span>FastAPI Backend</span>
          <strong>{backendStatus}</strong>
        </div>

        <div style={styles.statusRow}>
          <span>Supabase Database</span>
          <strong>{databaseStatus}</strong>
        </div>

        {error && <p style={styles.error}>{error}</p>}
      </section>

      <section style={styles.grid}>
        {modules.map((module) => {
          const Icon = module.icon

          return (
            <article key={module.name} style={styles.card}>
              <Icon size={28} color="#8b9cff" />
              <h3>{module.name}</h3>
              <p>{module.description}</p>
              <span style={styles.pending}>Coming soon</span>
            </article>
          )
        })}
      </section>

      <footer style={styles.footer}>
        RepoMind AI · Building the future of code intelligence
      </footer>
    </main>
  )
}

const styles = {
  page: {
    minHeight: '100vh',
    background: '#0b1020',
    color: '#f1f5f9',
    padding: '30px 7%',
    fontFamily: 'Inter, Arial, sans-serif'
  },

  nav: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: '12px',
    borderBottom: '1px solid #28334a',
    paddingBottom: '20px'
  },

  hero: {
    maxWidth: '760px',
    margin: '75px auto',
    textAlign: 'center'
  },

  tag: {
    color: '#8b9cff',
    letterSpacing: '2px',
    fontSize: '12px',
    fontWeight: 'bold'
  },

  highlight: {
    color: '#8b9cff'
  },

  status: {
    background: '#151d31',
    border: '1px solid #28334a',
    borderRadius: '14px',
    padding: '22px',
    maxWidth: '650px',
    margin: 'auto'
  },

  statusRow: {
    display: 'flex',
    justifyContent: 'space-between',
    gap: '12px',
    borderTop: '1px solid #28334a',
    padding: '14px 0'
  },

  grid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
    gap: '18px',
    marginTop: '50px'
  },

  card: {
    background: '#151d31',
    border: '1px solid #28334a',
    borderRadius: '14px',
    padding: '24px'
  },

  pending: {
    color: '#8b9cff',
    fontSize: '12px'
  },

  error: {
    color: '#ff7777'
  },

  footer: {
    textAlign: 'center',
    marginTop: '65px',
    color: '#8490a8',
    fontSize: '13px'
  }
}

export default App

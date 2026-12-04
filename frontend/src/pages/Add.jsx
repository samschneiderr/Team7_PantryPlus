import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useUser } from '../UserContext'

const CATEGORY_OPTIONS = [
  'Produce', 'Dairy', 'Meat & Seafood', 'Frozen', 'Bakery',
  'Beverages', 'Snacks', 'Condiments', 'Pantry', 'Other',
]

function Add() {
  const { currentUser } = useUser()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()

  const [name, setName] = useState('')
  const [quantity, setQuantity] = useState('')
  const [category, setCategory] = useState('')
  const [expirationDate, setExpirationDate] = useState('')
  const [errors, setErrors] = useState({})
  const [showToast, setShowToast] = useState(false)
  const [toastMessage, setToastMessage] = useState('✓ Log successful')
  const [scanMessage, setScanMessage] = useState('')
  const [autoSaving, setAutoSaving] = useState(false)

  const fetchEstimatedDate = async (itemName, itemCategory) => {
    try {
      const response = await fetch('/api/estimate-expiration', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: itemName, category: itemCategory }),
      })
      if (response.ok) {
        const data = await response.json()
        return data.expiration_date
      }
    } catch (err) {
      // fall through and return null below
    }
    return null
  }

  const autoAddScannedItem = async (itemName, itemCategory) => {
    setAutoSaving(true)
    const estimatedDate = await fetchEstimatedDate(itemName, itemCategory)

    try {
      const response = await fetch('/api/items', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: itemName,
          quantity: 1,
          category: itemCategory,
          expiration_date: estimatedDate,
          user_id: currentUser.id,
        }),
      })

      if (response.ok) {
        setToastMessage(`✓ Added: ${itemName}`)
        setShowToast(true)
        setTimeout(() => {
          navigate('/scan')
        }, 1200)
      } else {
        const data = await response.json()
        setScanMessage(data.error || 'Could not save this item automatically. Please enter it manually.')
        setAutoSaving(false)
      }
    } catch (err) {
      setScanMessage('Could not reach the server. Please enter the item manually.')
      setAutoSaving(false)
    }
  }

  useEffect(() => {
    const barcode = searchParams.get('barcode')
    if (!barcode) return

    fetch('/api/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ barcode, user_id: currentUser?.id }),
    })
      .then((res) => res.json())
      .then((result) => {
        if (result.success) {
          setName(result.item_name)
          setCategory(result.category || 'Other')
          setQuantity('1')
          setScanMessage(`✓ Recognized: ${result.item_name}. Adding to your pantry...`)
          autoAddScannedItem(result.item_name, result.category)
        } else {
          setScanMessage('Scan unsuccessful. Please enter the item manually.')
        }
      })
  }, [searchParams, currentUser])

  if (!currentUser) {
    return (
      <div className="page">
        <h1>Add Item</h1>
        <p className="subtitle">You're not logged in yet</p>
        <button className="btn-primary" onClick={() => navigate('/login')}>
          Go to Login
        </button>
      </div>
    )
  }

  const validate = () => {
    const newErrors = {}
    if (!name.trim()) newErrors.name = 'Name is required'
    if (!quantity || Number(quantity) <= 0) newErrors.quantity = 'Quantity must be above 0'
    return newErrors
  }

  const clearForm = () => {
    setName('')
    setQuantity('')
    setCategory('')
    setExpirationDate('')
    setScanMessage('')
  }

  const handleCategoryChange = (e) => {
    const newCategory = e.target.value
    setCategory(newCategory)
    if (!expirationDate && (name.trim() || newCategory)) {
      fetchEstimatedDate(name, newCategory).then((date) => {
        if (date) setExpirationDate(date)
      })
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    const validationErrors = validate()
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors)
      return
    }
    setErrors({})

    try {
      const response = await fetch('/api/items', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name,
          quantity: Number(quantity),
          category,
          expiration_date: expirationDate || null,
          user_id: currentUser.id,
        }),
      })

      if (response.ok) {
        clearForm()
        setToastMessage('✓ Log successful')
        setShowToast(true)
        setTimeout(() => setShowToast(false), 2500)
      } else {
        const data = await response.json()
        setErrors({ form: data.error || 'Something went wrong' })
      }
    } catch (err) {
      setErrors({ form: 'Could not reach the server. Is it running?' })
    }
  }

  if (autoSaving) {
    return (
      <div className="page">
        {showToast && <div className="toast">{toastMessage}</div>}
        <h1>Add Item</h1>
        {scanMessage && (
          <p style={{ color: 'var(--green-dark)', fontSize: '13px', marginTop: '12px', fontWeight: 700 }}>
            {scanMessage}
          </p>
        )}
      </div>
    )
  }

  return (
    <div className="page">
      {showToast && <div className="toast">{toastMessage}</div>}

      <h1>Add Item</h1>
      <p className="subtitle">Manually add an item to your pantry</p>

      {scanMessage && (
        <p style={{ color: scanMessage.startsWith('✓') ? 'var(--green-dark)' : '#c0392b', fontSize: '13px', marginBottom: '14px', fontWeight: 700 }}>
          {scanMessage}
        </p>
      )}

      <form onSubmit={handleSubmit} className="detect-card">
        <div className="field">
          <label>Name</label>
          <input
            type="text"
            className="value"
            style={{ width: '100%', border: 'none', outline: 'none', background: 'transparent' }}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Peanut Butter"
          />
          {errors.name && <p style={{ color: '#c0392b', fontSize: '12px', marginTop: '4px' }}>{errors.name}</p>}
        </div>

        <div className="field">
          <label>Quantity</label>
          <input
            type="number"
            min="0"
            step="0.1"
            className="value"
            style={{ width: '100%', border: 'none', outline: 'none', background: 'transparent' }}
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            placeholder="1"
          />
          {errors.quantity && <p style={{ color: '#c0392b', fontSize: '12px', marginTop: '4px' }}>{errors.quantity}</p>}
        </div>

        <div className="field">
          <label>Category</label>
          <select
            className="value"
            style={{ width: '100%', border: '1px solid var(--border)', outline: 'none' }}
            value={category}
            onChange={handleCategoryChange}
          >
            <option value="">Choose a category...</option>
            {CATEGORY_OPTIONS.map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </div>

        <div className="field">
          <label>Expiration Date</label>
          <input
            type="date"
            className="value"
            style={{ width: '100%', border: 'none', outline: 'none', background: 'transparent' }}
            value={expirationDate}
            onChange={(e) => setExpirationDate(e.target.value)}
          />
        </div>

        {errors.form && <p style={{ color: '#c0392b', fontSize: '13px', marginBottom: '12px' }}>{errors.form}</p>}

        <button type="submit" className="btn-primary">Add Item</button>
      </form>
    </div>
  )
}

export default Add
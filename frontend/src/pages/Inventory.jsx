import { useEffect, useState } from 'react'
import { useUser } from '../UserContext'
import ItemDetailModal from '../ItemDetailModal'

function getStatus(daysLeft) {
  if (daysLeft === null) return { label: 'No Date', className: 'settings-value' }
  if (daysLeft < 0) return { label: 'Expired', className: 'expired-status' }
  if (daysLeft <= 3) return { label: 'Expiring Soon', className: 'expiring' }
  return { label: 'Fresh', className: 'fresh-status' }
}

const isLowStock = (item) => item.status === 'active' && item.quantity < 2

const TABS = ['Active', 'Low Stock', 'Used', 'Thrown Out']

const SORT_OPTIONS = [
  { value: 'expiration-asc', label: 'Expiration (soonest first)' },
  { value: 'expiration-desc', label: 'Expiration (latest first)' },
  { value: 'name-asc', label: 'Name (A–Z)' },
  { value: 'name-desc', label: 'Name (Z–A)' },
  { value: 'quantity-asc', label: 'Quantity (low to high)' },
  { value: 'quantity-desc', label: 'Quantity (high to low)' },
]

const DEFAULT_SORT = 'expiration-asc'

const normalizeCategory = (category) => (category || '').trim().toLowerCase()

// Items with no expiration date always go last
function sortItems(list, sortBy) {
  const [field, direction] = sortBy.split('-')
  const flip = direction === 'desc' ? -1 : 1

  return [...list].sort((a, b) => {
    if (field === 'expiration') {
      if (!a.expiration_date && !b.expiration_date) return 0
      if (!a.expiration_date) return 1
      if (!b.expiration_date) return -1
      return a.expiration_date.localeCompare(b.expiration_date) * flip
    }
    if (field === 'name') {
      return a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }) * flip
    }
    return (a.quantity - b.quantity) * flip
  })
}

function Inventory() {
  const { currentUser } = useUser()
  const [items, setItems] = useState([])
  const [search, setSearch] = useState('')
  const [sortBy, setSortBy] = useState(DEFAULT_SORT)
  const [categoryFilter, setCategoryFilter] = useState('')
  const [selectedItem, setSelectedItem] = useState(null)
  const [activeTab, setActiveTab] = useState('Active')
  const [addedNames, setAddedNames] = useState([])

  const loadItems = () => {
    if (!currentUser) return
    fetch(`/api/items?user_id=${currentUser.id}`)
      .then((response) => response.json())
      .then(setItems)
  }

  useEffect(() => {
    loadItems()
  }, [currentUser])

  if (!currentUser) {
    return (
      <div className="page">
        <h1>Inventory</h1>
        <p className="subtitle">You're not logged in yet</p>
      </div>
    )
  }

  const handleMark = async (itemId, status) => {
    await fetch(`/api/items/${itemId}/status`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status, user_id: currentUser.id }),
    })
    loadItems()
  }

  const handleAddToShoppingList = async (itemName) => {
    await fetch('/api/shopping-list/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ item_name: itemName, user_id: currentUser.id }),
    })
    setAddedNames((prev) => [...prev, itemName])
  }

  const categories = []
  items.forEach((item) => {
    const name = (item.category || '').trim()
    if (name && !categories.some((c) => normalizeCategory(c) === normalizeCategory(name))) {
      categories.push(name)
    }
  })
  categories.sort((a, b) => a.localeCompare(b, undefined, { sensitivity: 'base' }))

  const matchesFilters = (item) =>
    item.name.toLowerCase().includes(search.toLowerCase()) &&
    (!categoryFilter || normalizeCategory(item.category) === normalizeCategory(categoryFilter))

  const filtersActive = search !== '' || categoryFilter !== '' || sortBy !== DEFAULT_SORT

  const clearFilters = () => {
    setSearch('')
    setCategoryFilter('')
    setSortBy(DEFAULT_SORT)
  }

  const visibleItems = sortItems(items.filter(matchesFilters), sortBy)

  const activeItems = visibleItems.filter((item) => item.status === 'active')
  const lowStockItems = visibleItems.filter(isLowStock)
  const usedItems = visibleItems.filter((item) => item.status === 'used')
  const thrownOutItems = visibleItems.filter((item) => item.status === 'thrown_out')

  // Pantry Health counts always reflect the whole inventory, not the
  // current search/filter/tab selection
  const allActiveItems = items.filter((item) => item.status === 'active')
  const expiredCount = allActiveItems.filter((item) => item.days_left !== null && item.days_left < 0).length
  const soonCount = allActiveItems.filter((item) => item.days_left !== null && item.days_left >= 0 && item.days_left <= 3).length
  const freshCount = allActiveItems.filter((item) => item.days_left === null || item.days_left > 3).length

  const renderEmpty = (message) => (
    <div className="empty">
      <p>{filtersActive ? 'No items match your filters.' : message}</p>
      {filtersActive && (
        <button className="icon-btn" onClick={clearFilters}>Clear filters</button>
      )}
    </div>
  )

  const renderActiveTab = () => (
    activeItems.length === 0 ? (
      renderEmpty('No active items found.')
    ) : (
      <div className="settings-list">
        {activeItems.map((item) => {
          const status = getStatus(item.days_left)
          return (
            <div className="inventory-item-row" key={item.id} onClick={() => setSelectedItem(item)} style={{ cursor: 'pointer' }}>
              <span className={`status-badge ${status.className}`}>{status.label}</span>
              <span className="inventory-item-name">{item.name}</span>

              <div className="inventory-item-actions" onClick={(e) => e.stopPropagation()}>
                <button
                  className="icon-btn icon-btn-used"
                  title="Mark Used"
                  onClick={() => item.quantity > 1 ? setSelectedItem(item) : handleMark(item.id, 'used')}
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                    <polyline points="20 6 9 17 4 12" />
                  </svg>
                </button>
                <button
                  className="icon-btn icon-btn-trash"
                  title="Throw Out"
                  onClick={() => item.quantity > 1 ? setSelectedItem(item) : handleMark(item.id, 'thrown_out')}
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <polyline points="3 6 5 6 21 6" />
                    <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                  </svg>
                </button>
              </div>
            </div>
          )
        })}
      </div>
    )
  )

  const renderLowStockTab = () => (
    lowStockItems.length === 0 ? (
      renderEmpty('Nothing is low on stock right now.')
    ) : (
      <div className="settings-list">
        {lowStockItems.map((item) => (
          <div className="settings-row" key={item.id}>
            <span>{item.name}</span>
            <span className="settings-value">{item.quantity} {item.unit} left</span>
            <button
              className="icon-btn"
              title="Add to Shopping List"
              disabled={addedNames.includes(item.name)}
              onClick={() => handleAddToShoppingList(item.name)}
            >
              {addedNames.includes(item.name) ? 'Added' : 'Add'}
            </button>
          </div>
        ))}
      </div>
    )
  )

  const renderSimpleTab = (list, label) => (
    list.length === 0 ? (
      renderEmpty(`No ${label.toLowerCase()} items found.`)
    ) : (
      <div className="settings-list">
        {list.map((item) => (
          <div className="settings-row" key={item.id}>
            <span>{item.name}</span>
            <span className="settings-value">{label}</span>
          </div>
        ))}
      </div>
    )
  )

  return (
    <div className="page">
      <h1>Inventory</h1>
      <p className="subtitle">Everything currently in your pantry</p>

      <div className="section-label" style={{ textAlign: 'center', marginBottom: '14px' }}>Pantry Health</div>
      <div style={{ display: 'flex', gap: '12px', marginBottom: '20px' }}>
        <div style={{ flex: 1, border: '1px solid var(--border)', borderRadius: '12px', padding: '16px', textAlign: 'center' }}>
          <div style={{ fontSize: '11px', fontWeight: 700, color: '#888', letterSpacing: '0.05em' }}>EXPIRED</div>
          <div style={{ fontSize: '28px', fontWeight: 800, color: '#c0392b', marginTop: '4px' }}>{expiredCount}</div>
        </div>
        <div style={{ flex: 1, border: '1px solid var(--border)', borderRadius: '12px', padding: '16px', textAlign: 'center' }}>
          <div style={{ fontSize: '11px', fontWeight: 700, color: '#888', letterSpacing: '0.05em' }}>SOON</div>
          <div style={{ fontSize: '28px', fontWeight: 800, color: '#b9770e', marginTop: '4px' }}>{soonCount}</div>
        </div>
        <div style={{ flex: 1, border: '1px solid var(--border)', borderRadius: '12px', padding: '16px', textAlign: 'center' }}>
          <div style={{ fontSize: '11px', fontWeight: 700, color: '#888', letterSpacing: '0.05em' }}>FRESH</div>
          <div style={{ fontSize: '28px', fontWeight: 800, color: 'var(--green-dark)', marginTop: '4px' }}>{freshCount}</div>
        </div>
      </div>

      <div className="field">
        <input
          type="text"
          className="value"
          style={{ width: '100%', border: '1px solid var(--border)', outline: 'none' }}
          placeholder="Search items..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      <div className="field" style={{ display: 'flex', gap: '8px' }}>
        <select
          className="value"
          style={{ flex: 1, border: '1px solid var(--border)', outline: 'none' }}
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          aria-label="Sort by"
        >
          {SORT_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
        </select>
        <select
          className="value"
          style={{ flex: 1, border: '1px solid var(--border)', outline: 'none' }}
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          aria-label="Filter by category"
        >
          <option value="">All categories</option>
          {categories.map((category) => (
            <option key={category} value={category}>{category}</option>
          ))}
        </select>
      </div>

      <div className="inventory-tabbar">
        {TABS.map((tab) => (
          <button
            key={tab}
            className={`inventory-tab${activeTab === tab ? ' active' : ''}`}
            onClick={() => setActiveTab(tab)}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === 'Active' && renderActiveTab()}
      {activeTab === 'Low Stock' && renderLowStockTab()}
      {activeTab === 'Used' && renderSimpleTab(usedItems, 'Used')}
      {activeTab === 'Thrown Out' && renderSimpleTab(thrownOutItems, 'Thrown Out')}

      {selectedItem && (
        <ItemDetailModal
          item={selectedItem}
          onClose={() => setSelectedItem(null)}
          onUpdated={loadItems}
        />
      )}
    </div>
  )
}

export default Inventory
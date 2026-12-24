import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import api from '../../services/api';
import { AlertCircle, Plus, MessageSquare, Calendar, Pin } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../../context/AuthContext';
import useBasePath from '../../hooks/useBasePath';

export default function NoticesList() {
  const base = useBasePath();
  const { user } = useAuth();
  const [notices, setNotices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [categories, setCategories] = useState([]);
  const [userRole, setUserRole] = useState(null);

  // Refetch notices when component comes into focus (e.g., after returning from detail page)
  const getUserRole = async () => {
    try {
      const response = await api.get('/auth/user-role/');
      setUserRole(response.data.role);
    } catch {
      console.error('Failed to get user role');
    }
  };

  const fetchNotices = async () => {
    try {
      const params = {};
      if (search) params.search = search;
      if (category) params.category = category;
      const response = await api.get('/notices/notices/', { params });
      setNotices(response.data.results || response.data);
      setError(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load notices');
      toast.error('Failed to load notices');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      if (search.length >= 3 || search.length === 0) {
        setLoading(true);
        fetchNotices();
      }
    }, 500);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, category]);

  useEffect(() => {
    const handleVisibilityChange = () => {
      if (!document.hidden) {
        fetchNotices();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => document.removeEventListener('visibilitychange', handleVisibilityChange);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const fetchCategories = async () => {
    try {
      const response = await api.get('/notices/notices/categories/');
      setCategories(response.data);
    } catch {
      console.error('Failed to load categories');
    }
  };

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      getUserRole();
      fetchCategories();
      fetchNotices();
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-danger/10 border border-danger/30 rounded-lg p-4 flex items-center gap-3">
        <AlertCircle className="text-danger" size={20} />
        <p className="text-danger">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold text-ink">Notices</h1>
        {(userRole === 'FACULTY' || userRole === 'ADMIN') && (
          <Link
            to={`${base}/notices/new`}
            className="bg-primary hover:bg-primary-dark text-white px-4 py-2 rounded-lg font-medium transition flex items-center gap-2"
          >
            <Plus size={18} />
            New Notice
          </Link>
        )}
      </div>

      {/* Filters */}
      <div className="flex gap-4 flex-wrap">
        <div className="flex-1 min-w-xs">
          <input
            type="text"
            placeholder="Search notices... (minimum 3 characters)"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
          {search.length > 0 && search.length < 3 && (
            <p className="text-xs text-warning mt-1">
              Type at least {3 - search.length} more character{3 - search.length !== 1 ? 's' : ''} to search
            </p>
          )}
        </div>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
        >
          <option value="">All Categories</option>
          {categories && categories.length > 0 && categories.map((cat) => {
            const catValue = cat.value || cat;
            const catLabel = cat.label || cat;
            return (
              <option key={catValue} value={catValue}>
                {catLabel}
              </option>
            );
          })}
        </select>
      </div>

      {/* Empty State */}
      {notices.length === 0 ? (
        <div className="bg-background border border-line rounded-lg p-12 text-center">
          <MessageSquare className="mx-auto mb-4 text-ink-muted" size={48} />
          <h3 className="text-lg font-semibold text-ink mb-2">No Notices</h3>
          <p className="text-ink-secondary">
            {search || category ? 'No notices match your filters' : 'No notices available yet'}
          </p>
        </div>
      ) : (
        <div className="grid gap-4">
          {notices.map((notice) => (
            <Link
              key={notice.id}
              to={
                user?.role === 'STUDENT'
                  ? `/student/notices/${notice.id}`
                  : `${base}/notices/${notice.id}`
              }
              className="bg-surface rounded-lg border border-line hover:shadow-md transition p-6 relative"
            >
              {notice.is_pinned && (
                <div className="absolute top-4 right-4 text-warning">
                  <Pin size={20} fill="currentColor" />
                </div>
              )}

              <div className="pr-8">
                <h3 className="text-lg font-semibold text-ink mb-2">{notice.title}</h3>
                <p className="text-ink-secondary text-sm mb-3 line-clamp-2">{notice.content}</p>

                {/* Meta Info */}
                <div className="flex flex-wrap gap-4 text-sm text-ink-secondary">
                  <div className="flex items-center gap-1">
                    <Calendar size={16} />
                    <span>{formatDate(notice.published_at || notice.created_at)}</span>
                  </div>
                  {notice.category && (
                    <span className="px-2 py-1 bg-primary/15 text-primary-dark rounded-full text-xs font-semibold">
                      {notice.category_display || notice.category}
                    </span>
                  )}
                </div>
              </div>

              {/* Status Badges */}
              <div className="absolute bottom-4 right-4 flex gap-2 items-center">
                {notice.is_published ? (
                  <span className="px-3 py-1 bg-success/15 text-success text-xs font-semibold rounded-full">
                    Published
                  </span>
                ) : (
                  <span className="px-3 py-1 bg-warning/15 text-warning text-xs font-semibold rounded-full">
                    Draft
                  </span>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

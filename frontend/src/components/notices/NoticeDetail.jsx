import  { useState, useEffect } from 'react';
import { useNavigate, useParams, Link } from 'react-router-dom';
import api from '../../services/api';
import { AlertCircle, Edit2, Trash2, ArrowLeft, Pin, PinOff, Calendar } from 'lucide-react';
import toast from 'react-hot-toast';
import useBasePath from '../../hooks/useBasePath';

export default function NoticeDetail() {
  const base = useBasePath();
  const navigate = useNavigate();
  const { id } = useParams();
  const [notice, setNotice] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [userRole, setUserRole] = useState(null);

  const getUserRole = async () => {
    try {
      const response = await api.get('/auth/user-role/');
      setUserRole(response.data.role);
    } catch (err) {
      console.error('Failed to get user role', err);
    }
  };

  const loadNotice = async () => {
    try {
      const response = await api.get(`/notices/notices/${id}/`);
      setNotice(response.data);
      setError(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load notice');
      toast.error('Failed to load notice');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      loadNotice();
      getUserRole();
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const handlePublish = async () => {
    try {
      setSubmitting(true);
      await api.post(`/notices/notices/${id}/publish/`);
      toast.success('Notice published successfully');
      loadNotice();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to publish');
    } finally {
      setSubmitting(false);
    }
  };

  const handleUnpublish = async () => {
    try {
      setSubmitting(true);
      await api.post(`/notices/notices/${id}/unpublish/`);
      toast.success('Notice unpublished successfully');
      loadNotice();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to unpublish');
    } finally {
      setSubmitting(false);
    }
  };

  const handlePin = async () => {
    try {
      setSubmitting(true);
      if (notice.is_pinned) {
        await api.post(`/notices/notices/${id}/unpin/`);
        toast.success('Notice unpinned');
      } else {
        await api.post(`/notices/notices/${id}/pin/`);
        toast.success('Notice pinned');
      }
      loadNotice();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update pin status');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm('Are you sure you want to delete this notice?')) {
      return;
    }

    try {
      setSubmitting(true);
      await api.delete(`/notices/notices/${id}/`);
      toast.success('Notice deleted successfully');
      navigate(`${base}/notices`);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to delete notice');
    } finally {
      setSubmitting(false);
    }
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

  if (!notice) {
    return <div className="text-ink-secondary">Notice not found</div>;
  }

  const isFacultyOrAdmin = userRole === 'FACULTY' || userRole === 'ADMIN';

  return (
    <div className="max-w-4xl">
      {/* Header */}
      <div className="flex items-start gap-4 mb-6">
        <button
          onClick={() => navigate(-1)}
          className="p-2 hover:bg-surface-secondary rounded-lg transition"
        >
          <ArrowLeft size={24} className="text-ink-secondary" />
        </button>
        <h1 className="text-base sm:text-xl font-bold text-ink">{notice.title}</h1>
      </div>

      <div className="bg-surface rounded-lg border border-line p-6">
        {/* Status Bar */}
        <div className="flex flex-wrap items-center gap-3 mb-6 pb-6 border-b border-line">
          {!notice.is_published ? (
            <span className="px-3 py-1 bg-warning/15 text-warning text-xs font-semibold rounded-full">
              Draft
            </span>
          ) : (
            <span className="px-3 py-1 bg-success/15 text-success text-xs font-semibold rounded-full">
              Published
            </span>
          )}

          {notice.is_pinned && (
            <span className="px-3 py-1 bg-warning/15 text-warning text-xs font-semibold rounded-full flex items-center gap-1">
              <Pin size={12} />
              Pinned
            </span>
          )}

          {isFacultyOrAdmin && (
            <div className="flex gap-2 ml-auto">
              <Link
                to={`${base}/notices/${id}/edit`}
                className="p-2 hover:bg-surface-secondary rounded-lg transition"
                title="Edit"
              >
                <Edit2 size={18} className="text-primary" />
              </Link>

              {!notice.is_published ? (
                <button
                  onClick={handlePublish}
                  disabled={submitting}
                  className="px-3 py-1 bg-success hover:bg-success/90 text-white text-xs font-semibold rounded-lg transition disabled:opacity-50"
                >
                  Publish
                </button>
              ) : (
                <button
                  onClick={handleUnpublish}
                  disabled={submitting}
                  className="px-3 py-1 bg-warning hover:bg-warning/90 text-white text-xs font-semibold rounded-lg transition disabled:opacity-50"
                >
                  Unpublish
                </button>
              )}

              {notice.is_published && (
                <button
                  onClick={handlePin}
                  disabled={submitting}
                  className="p-2 hover:bg-warning/20 rounded-lg transition disabled:opacity-50"
                  title={notice.is_pinned ? 'Unpin' : 'Pin'}
                >
                  {notice.is_pinned ? (
                    <PinOff size={18} className="text-warning" />
                  ) : (
                    <Pin size={18} className="text-ink-secondary" />
                  )}
                </button>
              )}

              <button
                onClick={handleDelete}
                disabled={submitting}
                className="p-2 hover:bg-danger/20 rounded-lg transition disabled:opacity-50"
                title="Delete"
              >
                <Trash2 size={18} className="text-danger" />
              </button>
            </div>
          )}
        </div>

        {/* Metadata */}
        <div className="flex flex-wrap gap-6 mb-6 pb-6 border-b border-line text-sm text-ink-secondary">
          <div className="flex items-center gap-2">
            <Calendar size={16} />
            <span>
              Created{' '}
              {new Date(notice.created_at).toLocaleDateString('en-US', {
                month: 'short',
                day: 'numeric',
                year: 'numeric',
              })}
            </span>
          </div>
          {notice.category && (
            <span className="px-2 py-1 bg-primary/15 text-primary-dark rounded-full text-xs font-semibold">
              {notice.category}
            </span>
          )}
          {notice.audience_type && (
            <span className="px-2 py-1 bg-info/15 text-info rounded-full text-xs font-semibold">
              Audience: {notice.audience_type}
            </span>
          )}
        </div>

        {/* Content */}
        <div className="prose prose-sm max-w-none">
          <div className="text-ink-secondary whitespace-pre-wrap leading-relaxed">
            {notice.content}
          </div>
        </div>
      </div>
    </div>
  );
}

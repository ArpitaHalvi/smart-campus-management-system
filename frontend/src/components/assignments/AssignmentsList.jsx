import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import api from '../../services/api';
import { Calendar, FileText, Users, ChevronRight, AlertCircle } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../../context/AuthContext';
import useBasePath from '../../hooks/useBasePath';

export default function AssignmentsList() {
  const base = useBasePath();
  const { user } = useAuth();
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  
  // Refetch assignments when component comes into focus (e.g., after returning from detail page)
  const fetchAssignments = async () => {
    try {
      const params = search ? { search } : {};
      const response = await api.get('/assignments/assignments/', { params });
      setAssignments(response.data.results || response.data);
      setError(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load assignments');
      toast.error('Failed to load assignments');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      if (search.length >= 3 || search.length === 0) {
        setLoading(true);
        fetchAssignments();
      }
    }, 500);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      // Initial load
      fetchAssignments();
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const handleVisibilityChange = () => {
      if (!document.hidden) {
        fetchAssignments();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => document.removeEventListener('visibilitychange', handleVisibilityChange);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const isOverdue = (deadline) => {
    return new Date(deadline) < new Date();
  };

  const daysUntilDeadline = (deadline) => {
    const now = new Date();
    const dead = new Date(deadline);
    const diff = Math.ceil((dead - now) / (1000 * 60 * 60 * 24));
    return diff;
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
        <div>
          <h3 className="font-semibold text-danger">Error Loading Assignments</h3>
          <p className="text-danger text-sm">{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold text-ink">Assignments</h1>
        {user?.role === 'FACULTY' && (
          <Link
            to={`${base}/assignments/new`}
            className="bg-primary hover:bg-primary-dark text-white px-4 py-2 rounded-lg font-medium transition"
          >
            + New Assignment
          </Link>
        )}
      </div>

      {/* Search Bar */}
      <div className="relative">
        <input
          type="text"
          placeholder="Search assignments... (minimum 3 characters)"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
        />
      </div>

      {/* Empty State */}
      {assignments.length === 0 ? (
        <div className="bg-background border border-line rounded-lg p-12 text-center">
          <FileText className="mx-auto mb-4 text-ink-muted" size={48} />
          <h3 className="text-lg font-semibold text-ink mb-2">No Assignments</h3>
          <p className="text-ink-secondary">
            {search
              ? 'No assignments match your search'
              : 'Create your first assignment to get started'}
          </p>
        </div>
      ) : (
        <div className="grid gap-4">
          {assignments.map((assignment) => {
            const daysLeft = daysUntilDeadline(assignment.deadline);
            const isOver = isOverdue(assignment.deadline);

            return (
              <Link
                key={assignment.id}
                to={
                  user?.role === 'STUDENT'
                    ? `/student/assignments/${assignment.id}`
                    : `${base}/assignments/${assignment.id}`
                }
                className="bg-surface rounded-lg border border-line hover:shadow-md transition p-6"
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <h3 className="text-lg font-semibold text-ink mb-2">
                      {assignment.title}
                    </h3>
                    <p className="text-ink-secondary text-sm mb-3 line-clamp-2">
                      {assignment.description}
                    </p>

                    {/* Meta Info */}
                    <div className="flex flex-wrap gap-4 text-sm text-ink-secondary">
                      <div className="flex items-center gap-1">
                        <Calendar size={16} />
                        <span>
                          {formatDate(assignment.deadline)}
                        </span>
                      </div>
                      <div className="flex items-center gap-1">
                        <Users size={16} />
                        <span>{assignment.submission_count} submissions</span>
                      </div>
                      <div className="flex items-center gap-1">
                        <span className="font-semibold">{assignment.max_marks} pts</span>
                      </div>
                    </div>
                  </div>

                  {/* Status Badge */}
                  <div className="flex flex-col items-end gap-2">
                    <div className="flex gap-2">
                      {!assignment.is_published && (
                        <span className="px-3 py-1 bg-warning/15 text-warning text-xs font-semibold rounded-full">
                          Draft
                        </span>
                      )}
                      {assignment.is_published && (
                        <span className="px-3 py-1 bg-success/15 text-success text-xs font-semibold rounded-full">
                          Published
                        </span>
                      )}
                    </div>

                    {/* Deadline Status */}
                    {assignment.is_published && (
                      <div
                        className={`text-xs font-semibold ${
                          isOver
                            ? 'text-danger'
                            : daysLeft <= 2
                            ? 'text-warning'
                            : 'text-ink-secondary'
                        }`}
                      >
                        {isOver
                          ? 'Deadline passed'
                          : daysLeft === 0
                          ? 'Due today'
                          : `${daysLeft} day${daysLeft !== 1 ? 's' : ''} left`}
                      </div>
                    )}

                    <ChevronRight className="text-ink-muted" size={20} />
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}

import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import api from '../../services/api';
import { AlertCircle, Eye, FileText, CheckCircle, Clock, RefreshCw } from 'lucide-react';
import toast from 'react-hot-toast';
import useBasePath from '../../hooks/useBasePath';

export default function SubmissionsList() {
  const base = useBasePath();
  const { id } = useParams();
  const [submissions, setSubmissions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshing, setRefreshing] = useState(false);

  const fetchSubmissions = async () => {
    try {
      const response = await api.get(`/assignments/assignments/${id}/submissions/`);
      setSubmissions(response.data.results || response.data);
      setError(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load submissions');
      toast.error('Failed to load submissions');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      fetchSubmissions();
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const handleRefresh = () => {
    setRefreshing(true);
    fetchSubmissions();
  };

  const formatDate = (dateString) => {
    if (!dateString) return '—';
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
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
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold text-ink">Submissions</h1>
        <div className="flex items-center gap-4">
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-2 px-3 py-2 text-primary hover:text-primary-dark font-medium text-sm disabled:opacity-50"
          >
            <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''} />
            Refresh
          </button>
          <div className="text-sm text-ink-secondary">
            Submitted:{' '}
            <span className="font-semibold text-ink">
              {submissions.filter((submission) => submission.id !== null).length} of {submissions.length}
            </span>
          </div>
        </div>
      </div>

      {submissions.length === 0 ? (
        <div className="bg-background border border-line rounded-lg p-12 text-center">
          <FileText className="mx-auto mb-4 text-ink-muted" size={48} />
          <h3 className="text-lg font-semibold text-ink mb-2">No students in this class</h3>
          <p className="text-ink-secondary">Students enrolled in the section will be listed here, with their submission status.</p>
        </div>
      ) : (
        <div className="bg-surface rounded-lg border border-line overflow-hidden">
          <table className="w-full">
            <thead className="bg-background border-b border-line">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-semibold text-ink-secondary uppercase">
                  Student
                </th>
                <th className="px-6 py-3 text-left text-xs font-semibold text-ink-secondary uppercase">
                  Submitted At
                </th>
                <th className="px-6 py-3 text-center text-xs font-semibold text-ink-secondary uppercase">
                  Status
                </th>
                <th className="px-6 py-3 text-center text-xs font-semibold text-ink-secondary uppercase">
                  Marks
                </th>
                <th className="px-6 py-3 text-center text-xs font-semibold text-ink-secondary uppercase">
                  Action
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {submissions.map((submission) => (
                <tr key={submission.id ?? `student-${submission.student}`} className="hover:bg-background transition">
                  <td className="px-6 py-4">
                    <div className="text-sm font-medium text-ink">
                      {submission.student_name || 'Anonymous'}
                    </div>
                    <div className="text-xs text-ink-muted">{submission.enrollment_number || submission.student_email}</div>
                  </td>
                  <td className="px-6 py-4 text-sm text-ink-secondary">
                    {formatDate(submission.submitted_at)}
                  </td>
                  <td className="px-6 py-4 text-center">
                    {submission.status === 'evaluated' ? (
                      <div className="inline-flex items-center gap-1 px-2 py-1 bg-success/15 text-success text-xs font-semibold rounded-full">
                        <CheckCircle size={14} />
                        Evaluated
                      </div>
                    ) : submission.id === null ? (
                      <div className="inline-flex items-center gap-1 px-2 py-1 bg-danger/10 text-danger text-xs font-semibold rounded-full">
                        <Clock size={14} />
                        Not submitted
                      </div>
                    ) : (
                      <div className="inline-flex items-center gap-1 px-2 py-1 bg-warning/15 text-warning text-xs font-semibold rounded-full">
                        <Clock size={14} />
                        {submission.status || 'Pending'}
                      </div>
                    )}
                  </td>
                  <td className="px-6 py-4 text-center">
                    {submission.status === 'evaluated' && submission.marks_obtained !== null ? (
                      <span className="text-sm font-semibold text-ink">
                        {submission.marks_obtained}
                      </span>
                    ) : (
                      <span className="text-sm text-ink-muted">-</span>
                    )}
                  </td>
                  <td className="px-6 py-4 text-center">
                    {submission.id === null ? (
                      <span className="text-sm text-ink-muted">Waiting for submission</span>
                    ) : base !== '/faculty' ? (
                      <span className="text-sm text-ink-muted">View only</span>
                    ) : submission.status !== 'evaluated' ? (
                      <Link
                        to={`${base}/assignments/${id}/submissions/${submission.id}/evaluate`}
                        className="inline-flex items-center gap-1 px-3 py-1 text-primary hover:text-primary-dark font-medium text-sm"
                      >
                        <Eye size={16} />
                        Evaluate
                      </Link>
                    ) : (
                      <Link
                        to={`${base}/assignments/${id}/submissions/${submission.id}/evaluate`}
                        className="inline-flex items-center gap-1 px-3 py-1 text-success hover:text-success font-medium text-sm"
                      >
                        <Eye size={16} />
                        Review
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

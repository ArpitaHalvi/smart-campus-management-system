import { useState, useEffect } from 'react';
import { useNavigate, useParams, Link } from 'react-router-dom';
import api from '../../services/api';
import { AlertCircle, Download, Edit2, Trash2, ArrowLeft, Users, FileText } from 'lucide-react';
import toast from 'react-hot-toast';
import useBasePath from '../../hooks/useBasePath';

export default function AssignmentDetail() {
  const base = useBasePath();
  const navigate = useNavigate();
  const { id } = useParams();
  const [assignment, setAssignment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [userRole, setUserRole] = useState(null);
  const [studentSubmission, setStudentSubmission] = useState(null);
  
  const getUserRole = async () => {
    try {
      const response = await api.get('/auth/user-role/');
      setUserRole(response.data.role);
    } catch (err) {
      console.error('Failed to get user role', err);
    }
  };

  const loadAssignment = async () => {
    try {
      const response = await api.get(`/assignments/assignments/${id}/`);
      setAssignment(response.data);
      setError(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load assignment');
      toast.error('Failed to load assignment');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      loadAssignment();
      getUserRole();
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const loadStudentSubmission = async () => {
    try {
      const response = await api.get('/assignments/submissions/my_submissions/');
      const mySubmission = response.data.results?.find((s) => s.assignment === parseInt(id)) || response.data.find((s) => s.assignment === parseInt(id));
      if (mySubmission) {
        setStudentSubmission(mySubmission);
      }
    } catch {
      console.error('Failed to load student submission');
    }
  };

  useEffect(() => {
    // Start loading from a callback so the effect itself sets no state
    const timer = setTimeout(() => {
      if (userRole === 'STUDENT') {
        loadStudentSubmission();
      }
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [userRole, id]);

  const handlePublish = async () => {
    try {
      setSubmitting(true);
      await api.post(`/assignments/assignments/${id}/publish/`);
      toast.success('Assignment published successfully');
      loadAssignment();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to publish');
    } finally {
      setSubmitting(false);
    }
  };

  const handleUnpublish = async () => {
    try {
      setSubmitting(true);
      await api.post(`/assignments/assignments/${id}/unpublish/`);
      toast.success('Assignment unpublished successfully');
      loadAssignment();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to unpublish');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm('Are you sure you want to delete this assignment?')) {
      return;
    }

    try {
      setSubmitting(true);
      await api.delete(`/assignments/assignments/${id}/`);
      toast.success('Assignment deleted successfully');
      navigate(`${base}/assignments`);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to delete assignment');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDownloadFile = async () => {
    try {
      const response = await api.get(`/assignments/assignments/${id}/download_attachment/`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(response.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `assignment-${id}-attachment`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch {
      toast.error('Failed to download attachment');
    }
  };

  const handleDownloadSubmission = async () => {
    try {
      const response = await api.get(`/assignments/submissions/${studentSubmission.id}/download_submission/`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(response.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `submission-${studentSubmission.id}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch {
      toast.error('Failed to download submission');
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'pending':
        return 'bg-surface-secondary text-ink';
      case 'submitted':
        return 'bg-primary/15 text-primary-dark';
      case 'late':
        return 'bg-warning/15 text-warning';
      case 'evaluated':
        return 'bg-success/15 text-success';
      default:
        return 'bg-surface-secondary text-ink';
    }
  };

  const getStatusLabel = (status) => {
    switch (status) {
      case 'pending':
        return 'Not Submitted';
      case 'submitted':
        return 'Submitted';
      case 'late':
        return 'Submitted Late';
      case 'evaluated':
        return 'Evaluated';
      default:
        return status;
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

  if (!assignment) {
    return <div className="text-ink-secondary">Assignment not found</div>;
  }

  const isFacultyOrAdmin = userRole === 'FACULTY' || userRole === 'ADMIN';
  const isOverdue = new Date(assignment.deadline) < new Date();
  const daysLeft = Math.ceil((new Date(assignment.deadline) - new Date()) / (1000 * 60 * 60 * 24));

  return (
    <div className="max-w-4xl">
      {/* Header */}
      <div className="flex items-center gap-4 mb-6">
        <button
          onClick={() => navigate(-1)}
          className="p-2 hover:bg-surface-secondary rounded-lg transition"
        >
          <ArrowLeft size={24} className="text-ink-secondary" />
        </button>
        <h1 className="text-3xl font-bold text-ink">{assignment.title}</h1>
      </div>

      <div className="grid gap-6">
        {/* Main Content */}
        <div className="bg-surface rounded-lg border border-line p-6">
          {/* Status Bar */}
          <div className="flex flex-wrap items-center gap-3 mb-6 pb-6 border-b border-line">
            {!assignment.is_published ? (
              <span className="px-3 py-1 bg-warning/15 text-warning text-xs font-semibold rounded-full">
                Draft
              </span>
            ) : (
              <span className="px-3 py-1 bg-success/15 text-success text-xs font-semibold rounded-full">
                Published
              </span>
            )}

            {assignment.is_published && (
              <div
                className={`text-xs font-semibold ${
                  isOverdue
                    ? 'text-danger'
                    : daysLeft <= 2
                    ? 'text-warning'
                    : 'text-ink-secondary'
                }`}
              >
                {isOverdue
                  ? 'Deadline passed'
                  : daysLeft === 0
                  ? 'Due today'
                  : `${daysLeft} day${daysLeft !== 1 ? 's' : ''} left`}
              </div>
            )}

            {isFacultyOrAdmin && (
              <div className="flex gap-2 ml-auto">
                {userRole === 'FACULTY' && (
                  <Link
                    to={`${base}/assignments/${id}/edit`}
                    className="p-2 hover:bg-surface-secondary rounded-lg transition"
                    title="Edit"
                  >
                    <Edit2 size={18} className="text-primary" />
                  </Link>
                )}
                {!assignment.is_published ? (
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
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6 pb-6 border-b border-line">
            <div>
              <p className="text-xs text-ink-secondary font-semibold uppercase">Subject</p>
              <p className="text-sm font-medium text-ink">{assignment.subject_name}</p>
            </div>
            <div>
              <p className="text-xs text-ink-secondary font-semibold uppercase">Max Marks</p>
              <p className="text-sm font-medium text-ink">{assignment.max_marks}</p>
            </div>
            <div>
              <p className="text-xs text-ink-secondary font-semibold uppercase">Deadline</p>
              <p className="text-sm font-medium text-ink">
                {new Date(assignment.deadline).toLocaleDateString('en-US', {
                  month: 'short',
                  day: 'numeric',
                  year: 'numeric',
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </p>
            </div>
            <div>
              <p className="text-xs text-ink-secondary font-semibold uppercase">Submissions</p>
              <p className="text-sm font-medium text-ink">{assignment.submission_count}</p>
            </div>
          </div>

          {/* Description */}
          <div className="mb-6">
            <h2 className="text-lg font-semibold text-ink mb-2">Description</h2>
            <p className="text-ink-secondary whitespace-pre-wrap">{assignment.description}</p>
          </div>

          {/* Instructions */}
          {assignment.instructions && (
            <div className="mb-6">
              <h2 className="text-lg font-semibold text-ink mb-2">Instructions</h2>
              <p className="text-ink-secondary whitespace-pre-wrap">{assignment.instructions}</p>
            </div>
          )}

          {/* File Attachment */}
          {assignment.file_url && (
            <div>
              <h2 className="text-lg font-semibold text-ink mb-2">Attachment</h2>
              <button
                onClick={handleDownloadFile}
                className="inline-flex items-center gap-2 px-4 py-2 bg-primary/10 text-primary border border-primary-light rounded-lg hover:bg-primary/20 transition"
              >
                <Download size={18} />
                Download Attachment
              </button>
            </div>
          )}
        </div>

        {/* Submissions (Faculty only) */}
        {isFacultyOrAdmin && (
          <div className="bg-surface rounded-lg border border-line p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-ink flex items-center gap-2">
                <Users size={20} />
                Submissions
              </h2>
              <Link
                to={`${base}/assignments/${id}/submissions`}
                className="text-primary hover:text-primary-dark font-medium text-sm"
              >
                View All →
              </Link>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="bg-primary/10 rounded-lg p-4">
                <p className="text-xs text-primary font-semibold uppercase">Total Submissions</p>
                <p className="text-2xl font-bold text-primary-dark">{assignment.submission_count}</p>
              </div>
              <div className="bg-success/10 rounded-lg p-4">
                <p className="text-xs text-success font-semibold uppercase">Evaluated</p>
                <p className="text-2xl font-bold text-success">{assignment.evaluated_count || 0}</p>
              </div>
            </div>
          </div>
        )}

        {/* Student Actions */}
        {userRole === 'STUDENT' && assignment.is_published && (
          <>
            {/* Submission Status Section - M3-19 */}
            {studentSubmission && (
              <div className="bg-surface rounded-lg border border-line p-6 space-y-4">
                <h2 className="text-lg font-semibold text-ink">Your Submission</h2>
                
                {/* Status Badge */}
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs text-ink-secondary font-semibold uppercase mb-2">Submission Status</p>
                    <span className={`px-3 py-1 text-xs font-semibold rounded-full ${getStatusColor(studentSubmission.status)}`}>
                      {getStatusLabel(studentSubmission.status)}
                    </span>
                  </div>
                  {studentSubmission.is_late && (
                    <span className="text-sm font-semibold text-warning">
                      {studentSubmission.days_late} day{studentSubmission.days_late !== 1 ? 's' : ''} late
                    </span>
                  )}
                </div>

                {/* Submitted At */}
                <div className="bg-background rounded-lg p-3">
                  <p className="text-xs text-ink-secondary font-semibold uppercase">Submitted At</p>
                  <p className="text-sm font-medium text-ink">
                    {new Date(studentSubmission.submitted_at).toLocaleDateString('en-US', {
                      month: 'short',
                      day: 'numeric',
                      year: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </p>
                </div>

                {/* View/Download Submission - M3-21 */}
                <div>
                  <p className="text-xs text-ink-secondary font-semibold uppercase mb-2">Your Submission File</p>
                  <button
                    onClick={handleDownloadSubmission}
                    className="inline-flex items-center gap-2 px-4 py-2 bg-primary/10 text-primary border border-primary-light rounded-lg hover:bg-primary/20 transition"
                  >
                    <Download size={18} />
                    Download Your Submission
                  </button>
                </div>

                {/* Evaluation Results - M3-29 */}
                {studentSubmission.status === 'evaluated' && (
                  <div className="border-t border-line pt-4 space-y-3">
                    <h3 className="font-semibold text-ink">Evaluation Results</h3>
                    
                    {/* Marks: the API withholds them until faculty publish the result */}
                    {studentSubmission.marks_obtained === null || studentSubmission.marks_obtained === undefined ? (
                      <div className="bg-warning/10 rounded-lg p-3">
                        <p className="text-sm text-warning">
                          Your work has been evaluated. The result has not been published yet.
                        </p>
                      </div>
                    ) : (
                    <div className="bg-success/10 rounded-lg p-3">
                      <p className="text-xs text-success font-semibold uppercase">Marks Obtained</p>
                      <p className="text-2xl font-bold text-success">
                        {studentSubmission.marks_obtained}/{assignment.max_marks}
                      </p>
                      <p className="text-xs text-success mt-1">
                        {studentSubmission.marks_obtained !== null && 
                          `${((studentSubmission.marks_obtained / assignment.max_marks) * 100).toFixed(1)}%`
                        }
                      </p>
                    </div>
                    )}

                    {/* Feedback */}
                    {studentSubmission.feedback_visible && studentSubmission.feedback && (
                      <div className="bg-primary/10 rounded-lg p-3">
                        <p className="text-xs text-primary font-semibold uppercase">Feedback</p>
                        <p className="text-sm text-primary-dark mt-2 whitespace-pre-wrap">
                          {studentSubmission.feedback}
                        </p>
                      </div>
                    )}
                    
                    {!studentSubmission.feedback_visible && studentSubmission.marks_obtained != null && (
                      <div className="bg-warning/10 rounded-lg p-3">
                        <p className="text-sm text-warning">
                          Feedback is not visible yet. Your instructor will share it soon.
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* Submit Button - if no submission or allow resubmit */}
            {(!studentSubmission || assignment.allow_resubmission) && (
              <div className="bg-primary/10 border border-primary-light rounded-lg p-6">
                <Link
                  to={`/student/assignments/${id}/submit`}
                  className="inline-flex items-center gap-2 px-6 py-2 bg-primary hover:bg-primary-dark text-white rounded-lg font-medium transition"
                >
                  <FileText size={18} />
                  {studentSubmission ? 'Resubmit Assignment' : 'Submit Assignment'}
                </Link>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

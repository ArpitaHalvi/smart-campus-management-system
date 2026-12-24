import { useState, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import api from '../../services/api';
import { AlertCircle, Save, X } from 'lucide-react';
import toast from 'react-hot-toast';
import useBasePath from '../../hooks/useBasePath';

export default function AssignmentForm() {
  const base = useBasePath();
  const navigate = useNavigate();
  const { id } = useParams();
  const [loading, setLoading] = useState(Boolean(id));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [file, setFile] = useState(null);
  const [semesters, setSemesters] = useState([]);
  const [sections, setSections] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [formData, setFormData] = useState({
    title: '',
    description: '',
    instructions: '',
    subject: '',
    max_marks: 10,
    deadline: '',
    semester: '',
    section: '',
    file_url: null,
    allow_resubmission: false,
  });

  const fetchSemestersAndSections = async () => {
    try {
      const [semesterRes, sectionRes] = await Promise.all([
        api.get('/academics/semesters/'),
        api.get('/academics/sections/'),
      ]);
      setSemesters(semesterRes.data.results || semesterRes.data);
      setSections(sectionRes.data.results || sectionRes.data);
    } catch (err) {
      console.error('Failed to load semesters/sections', err);
    }
  };

  const loadAssignment = async () => {
    try {
      const response = await api.get(`/assignments/assignments/${id}/`);
      
      // Convert ISO datetime strings to datetime-local format (YYYY-MM-DDTHH:mm)
      const toDatetimeLocal = (isoString) => {
        if (!isoString) return '';
        const date = new Date(isoString);
        return date.toISOString().slice(0, 16);
      };
      
      setFormData({
        title: response.data.title,
        description: response.data.description,
        instructions: response.data.instructions || '',
        subject: response.data.subject || '',
        max_marks: response.data.max_marks,
        deadline: toDatetimeLocal(response.data.deadline),
        semester: response.data.semester,
        section: response.data.section,
        file_url: response.data.file_url,
        allow_resubmission: response.data.allow_resubmission || false,
      });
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
      fetchSemestersAndSections();
      if (id) {
        loadAssignment();
      }
    }, 0);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  // Subjects taught to the chosen section (the assignment is linked to one of them)
  useEffect(() => {
    if (!formData.section) return undefined;
    let cancelled = false;
    api
      .get('/subjects/', { params: { section: formData.section, page_size: 200 } })
      .then((res) => {
        if (!cancelled) setSubjects((res.data.results || res.data).filter((item) => item.is_active !== false));
      })
      .catch(() => {
        if (!cancelled) setSubjects([]);
      });
    return () => {
      cancelled = true;
    };
  }, [formData.section]);

  const handleInputChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value,
      // a subject belongs to one class, so changing the class clears it
      ...(name === 'section' || name === 'semester' ? { subject: '' } : {}),
    }));
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      if (selectedFile.size > 10 * 1024 * 1024) {
        toast.error('File size exceeds 10MB limit');
        return;
      }
      if (!/\.(pdf|doc|docx)$/i.test(selectedFile.name)) {
        toast.error('Only PDF, DOC, and DOCX files are allowed');
        return;
      }
      setFile(selectedFile);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    // Validate required fields
    const validationError = validateForm();
    if (validationError) {
      setError(validationError);
      setSubmitting(false);
      return;
    }

    try {
      const formDataObj = new FormData();
      formDataObj.append('title', formData.title);
      formDataObj.append('description', formData.description);
      formDataObj.append('instructions', formData.instructions);
      formDataObj.append('subject', formData.subject);
      formDataObj.append('max_marks', formData.max_marks);
      formDataObj.append('deadline', formData.deadline);
      formDataObj.append('semester', formData.semester);
      formDataObj.append('section', formData.section);
      formDataObj.append('allow_resubmission', formData.allow_resubmission);

      if (file) {
        formDataObj.append('attachment', file);
      }

      if (id) {
        await api.patch(`/assignments/assignments/${id}/`, formDataObj, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
        toast.success('Assignment updated successfully');
      } else {
        await api.post('/assignments/assignments/', formDataObj, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
        toast.success('Assignment created successfully');
      }

      navigate(`${base}/assignments`);
    } catch (err) {
      const data = err.response?.data;
      // Show the first message from the API, whichever field it belongs to
      const firstFieldError = data && typeof data === 'object'
        ? Object.values(data).flat().find((value) => typeof value === 'string')
        : null;
      const message = data?.detail || firstFieldError || 'Failed to save assignment';
      setError(message);
      toast.error(message);
    } finally {
      setSubmitting(false);
    }
  };

  const validateForm = () => {
    // Check required fields
    if (!formData.title || !formData.description || !formData.subject || !formData.max_marks || !formData.deadline || !formData.semester || !formData.section) {
      return 'All required fields must be filled.';
    }

    // Check max marks is positive
    if (parseInt(formData.max_marks) <= 0) {
      return 'Maximum marks must be greater than 0.';
    }

    return null;
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-3xl font-bold text-ink">
          {id ? 'Edit Assignment' : 'Create Assignment'}
        </h1>
        <button
          onClick={() => navigate(-1)}
          className="p-2 hover:bg-surface-secondary rounded-lg transition"
        >
          <X size={24} className="text-ink-secondary" />
        </button>
      </div>

      {error && (
        <div className="mb-4 bg-danger/10 border border-danger/30 rounded-lg p-4 flex items-center gap-3">
          <AlertCircle className="text-danger" size={20} />
          <p className="text-danger">{error}</p>
        </div>
      )}

      <form onSubmit={handleSubmit} className="bg-surface rounded-lg border border-line p-6 space-y-6">
        {/* Title */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Title *
          </label>
          <input
            type="text"
            name="title"
            value={formData.title}
            onChange={handleInputChange}
            required
            placeholder="Enter assignment title"
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
        </div>

        {/* Semester */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Semester *
          </label>
          <select
            name="semester"
            value={formData.semester}
            onChange={handleInputChange}
            required
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          >
            <option value="">Select Semester</option>
            {semesters.map((sem) => (
              <option key={sem.id} value={sem.id}>
                {sem.name}
              </option>
            ))}
          </select>
        </div>

        {/* Section */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Section *
          </label>
          <select
            name="section"
            value={formData.section}
            onChange={handleInputChange}
            required
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          >
            <option value="">Select Section</option>
            {sections.map((sec) => (
              <option key={sec.id} value={sec.id}>
                {sec.name}
              </option>
            ))}
          </select>
        </div>


        {/* Subject */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Subject *
          </label>
          <select
            name="subject"
            value={formData.subject}
            onChange={handleInputChange}
            required
            disabled={!formData.section}
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none disabled:opacity-60"
          >
            <option value="">
              {formData.section ? 'Select a subject' : 'Choose the section first'}
            </option>
            {(formData.section ? subjects : []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.code} - {item.name}
              </option>
            ))}
          </select>
          {formData.section && subjects.length === 0 && (
            <p className="mt-1 text-xs text-ink-muted">No active subjects are set up for this section.</p>
          )}
        </div>

        {/* Description */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Description *
          </label>
          <textarea
            name="description"
            value={formData.description}
            onChange={handleInputChange}
            required
            rows="4"
            placeholder="Provide a detailed description of the assignment"
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
        </div>

        {/* Instructions */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Instructions
          </label>
          <textarea
            name="instructions"
            value={formData.instructions}
            onChange={handleInputChange}
            rows="4"
            placeholder="Provide submission guidelines and instructions"
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
        </div>

        {/* Allow Resubmission */}
        <div className="flex items-center gap-3 p-4 bg-primary/10 rounded-lg border border-primary-light">
          <input
            type="checkbox"
            id="allow_resubmission"
            name="allow_resubmission"
            checked={formData.allow_resubmission}
            onChange={handleInputChange}
            className="w-5 h-5 text-primary rounded focus:ring-2 focus:ring-primary cursor-pointer"
          />
          <label htmlFor="allow_resubmission" className="text-sm font-medium text-ink-secondary cursor-pointer">
            Allow students to resubmit assignments
          </label>
        </div>

        {/* Max Marks */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Maximum Marks *
          </label>
          <input
            type="number"
            name="max_marks"
            value={formData.max_marks}
            onChange={handleInputChange}
            required
            min="1"
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
        </div>

        {/* Deadline */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Deadline *
          </label>
          <input
            type="datetime-local"
            name="deadline"
            value={formData.deadline}
            onChange={handleInputChange}
            required
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
        </div>

        {/* File Attachment */}
        <div>
          <label className="block text-sm font-semibold text-ink-secondary mb-2">
            Attachment (Optional)
          </label>
          <p className="text-xs text-ink-secondary mb-2">Allowed: PDF, DOC, DOCX, TXT, ZIP (Max 10MB)</p>
          <input
            type="file"
            onChange={handleFileChange}
            className="w-full px-4 py-2 border border-line-strong rounded-lg bg-surface text-ink placeholder:text-ink-muted hover:border-ink-muted focus:border-primary focus:ring-2 focus:ring-primary/20 focus:outline-none"
          />
          {file && <p className="mt-2 text-sm text-success">Selected: {file.name}</p>}
          {formData.file_url && !file && (
            <p className="mt-2 text-sm text-primary">Current file attached</p>
          )}
        </div>

        {/* Buttons */}
        <div className="flex gap-3 pt-4">
          <button
            type="submit"
            disabled={submitting}
            className="flex-1 bg-primary hover:bg-primary-dark text-white px-6 py-2 rounded-lg font-medium transition disabled:opacity-50 flex items-center justify-center gap-2"
          >
            <Save size={18} />
            {submitting ? 'Saving...' : 'Save Assignment'}
          </button>
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="px-6 py-2 border border-line-strong text-ink-secondary rounded-lg font-medium hover:bg-background transition"
          >
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}

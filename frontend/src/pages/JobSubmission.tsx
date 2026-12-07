import { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api';
import { sample, type Job } from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';

type Mode = 'text' | 'image' | 'voice';
type SpeechError = 'unsupported' | 'denied' | 'missing-microphone' | 'no-speech' | 'network' | 'interrupted' | 'failed';

type SpeechResult = { isFinal: boolean; [index: number]: { transcript: string } };
type SpeechResultEvent = Event & { results: { length: number; [index: number]: SpeechResult } };
type SpeechRecognitionLike = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: SpeechResultEvent) => void) | null;
  onerror: ((event: Event & { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};

type SpeechWindow = Window & {
  SpeechRecognition?: new () => SpeechRecognitionLike;
  webkitSpeechRecognition?: new () => SpeechRecognitionLike;
};

export function JobSubmission({
  onJob,
}: {
  onJob: (j: Job) => void;
}) {
  const [text, T] = useState('');
  const [file, F] = useState<File | null>(null);
  const [mode, M] = useState<Mode>('text');
  const [preview, V] = useState('');
  const [dragging, setDragging] = useState(false);
  const [fileError, setFileError] = useState('');
  const [voiceInput, setVoiceInput] = useState<'speak' | 'upload'>('speak');
  const [speechLanguage, setSpeechLanguage] = useState('ms-MY');
  const [listening, setListening] = useState(false);
  const [speechError, setSpeechError] = useState<SpeechError | null>(null);
  const [interimTranscript, setInterimTranscript] = useState('');

  const fileInput = useRef<HTMLInputElement>(null);
  const recognition = useRef<SpeechRecognitionLike | null>(null);

  const a = useAction();
  const nav = useNavigate();
  const { t } = useUI();

  function stopListening(abort = false) {
    if (recognition.current) {
      if (abort) recognition.current.abort();
      else recognition.current.stop();
      recognition.current = null;
    }
    setListening(false);
    setInterimTranscript('');
  }

  function startListening() {
    const SpeechRecognition = (window as SpeechWindow).SpeechRecognition
      ?? (window as SpeechWindow).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setSpeechError('unsupported');
      return;
    }

    setSpeechError(null);
    setInterimTranscript('');
    T('');

    try {
      const instance = new SpeechRecognition();
      instance.lang = speechLanguage;
      instance.interimResults = true;
      instance.continuous = true;
      instance.onresult = event => {
        let finalText = '';
        let interimText = '';
        for (let index = 0; index < event.results.length; index += 1) {
          const result = event.results[index];
          if (result.isFinal) finalText += result[0].transcript;
          else interimText += result[0].transcript;
        }
        T(`${finalText}${interimText}`.trimStart().slice(0, 10000));
        setInterimTranscript(interimText);
      };
      instance.onerror = event => {
        const errors: Record<string, SpeechError> = {
          'not-allowed': 'denied',
          'service-not-allowed': 'denied',
          'audio-capture': 'missing-microphone',
          'no-speech': 'no-speech',
          network: 'network',
          aborted: 'interrupted',
        };
        setSpeechError(errors[event.error] ?? 'failed');
        setListening(false);
        recognition.current = null;
      };
      instance.onend = () => {
        setListening(false);
        setInterimTranscript('');
        recognition.current = null;
      };
      recognition.current = instance;
      instance.start();
      setListening(true);
    } catch {
      recognition.current = null;
      setListening(false);
      setSpeechError('failed');
    }
  }

  useEffect(() => () => {
    recognition.current?.abort();
    recognition.current = null;
  }, []);

  useEffect(() => {
    V('');

    if (!file) return;

    const url = URL.createObjectURL(file);
    V(url);

    return () => URL.revokeObjectURL(url);
  }, [file]);

  function validFile(selected: File) {
      if (selected.size === 0) return false;

      if (mode === 'image') {
          return (
              selected.size <= 5 * 1024 * 1024 &&
              [
                  'image/png',
                  'image/jpeg',
                  'image/webp'
              ].includes(selected.type)
          );
      }

      if (mode === 'voice') {
          return (
              selected.size <= 10 * 1024 * 1024 &&
              [
                  'audio/ogg',
                  'audio/mpeg',
                  'audio/mp4',
                  'audio/x-m4a',
                  'audio/wav',
                  'audio/x-wav'
              ].includes(selected.type)
          );
      }

      return false;
  }

  function selectFile(selected: File | null) {
    if (!selected) return;

    if (!validFile(selected)) {
      F(null);
      setFileError('invalid');
      return;
    }

    setFileError('');
    F(selected);
  }

  function removeFile() {
    F(null);
    V('');
    setFileError('');

    if (fileInput.current) {
      fileInput.current.value = '';
    }
  }

  const tabs: {
      value: Mode;
      label: string;
      description: string;
  }[] = [
      {
          value: 'text',
          label: t('Mesej teks', 'Text message'),
          description: t(
              'Salin dan tampal',
              'Copy and paste'
          ),
      },
      {
          value: 'image',
          label: t('Tangkapan skrin', 'Screenshot'),
          description: 'PNG, JPG, WebP',
      },
      {
          value: 'voice',
          label: t('Rakaman suara', 'Voice note'),
          description: 'MP3, M4A, WAV, OGG',
      },
  ];

  const usesTextInput = mode === 'text' || (mode === 'voice' && voiceInput === 'speak');

  const steps = [
      t('Tawaran', 'Submit'),
      t('Semakan', 'Review'),
      t('Persetujuan', 'Agreement'),
      t('Pengesahan', 'Confirm'),
  ];

  return (
      <div className="dj-submission">

          <Link
              className="dj-back-link"
              to="/dashboard"
          >
              <span aria-hidden="true">←</span>
              {t(
                  'Kembali ke papan pemuka',
                  'Back to dashboard'
              )}
          </Link>

          <ol
              className="dj-progress"
              aria-label={t(
                  'Kemajuan persetujuan',
                  'Agreement progress'
              )}
          >
              {steps.map((step, index) => (
                  <li
                      key={index}
                      className={
                          index === 0
                              ? 'is-current'
                              : ''
                      }
                      aria-current={
                          index === 0
                              ? 'step'
                              : undefined
                      }
                  >
                      <span
                          className="dj-progress-line"
                          aria-hidden="true"
                      />

                      <span>
                          {index + 1}. {step}
                      </span>
                  </li>
              ))}
          </ol>

          <div className="dj-submission-heading">
              <h1>
                  {t(
                      'Apakah tawaran kerja anda?',
                      'What job have you been offered?'
                  )}
              </h1>

              <p>
                  {t(
                      'Masukkan mesej asal daripada pihak yang menawarkan kerja kepada anda.',
                      'Add the original message from the person offering you work.'
                  )}
              </p>
          </div>

          <Card>

          <div
              className="dj-input-modes"
              role="group"
              aria-label={t(
                  'Jenis tawaran',
                  'Offer input type'
              )}
          >
              {tabs.map(tab => (
                  <button
                      key={tab.value}
                      type="button"
                      className={`dj-mode-button ${
                          mode === tab.value
                              ? 'is-selected'
                              : ''
                      }`}
                      aria-pressed={mode === tab.value}
                      disabled={a.busy}
                      onClick={() => {
                          stopListening(true);
                          M(tab.value);
                          removeFile();
                          setDragging(false);
                      }}
                  >
                      <svg
                          width="24"
                          height="24"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.6"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          aria-hidden="true"
                      >
                          {tab.value === 'text' ? (
                              <>
                                  <path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8z" />
                                  <path d="M8 10h8M8 14h5" />
                              </>
                          ) : tab.value === 'image' ? (
                              <>
                                  <rect
                                      x="3"
                                      y="3"
                                      width="18"
                                      height="18"
                                      rx="2"
                                  />
                                  <circle
                                      cx="8.5"
                                      cy="8.5"
                                      r="1.5"
                                  />
                                  <path d="m21 15-5-5L5 21" />
                              </>
                          ) : (
                              <>
                                  <rect
                                      x="9"
                                      y="2"
                                      width="6"
                                      height="12"
                                      rx="3"
                                  />
                                  <path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8" />
                              </>
                          )}
                      </svg>

                      <strong>{tab.label}</strong>

                      <small>{tab.description}</small>

                  </button>
              ))}
          </div>

        {mode === 'text' ? (
          <>
            <label>
                {t(
                    'Mesej WhatsApp / tawaran kerja',
                    'WhatsApp / job message'
                )}

                <textarea
                    value={text}
                    maxLength={10000}
                    onChange={e => T(e.target.value)}
                    placeholder={t(
                        'Tampal tawaran kerja anda...',
                        'Paste your job offer...'
                    )}
                />

                <small className="muted">
                    {text.length.toLocaleString()} / 10,000
                </small>
            </label>

            <div className="dj-text-actions">

                <button
                    type="button"
                    className="dj-inline-action"
                    disabled={a.busy}
                    onClick={() =>
                        a.run(async () =>
                            T(
                                (await navigator.clipboard.readText())
                                    .slice(0, 10000)
                            )
                        )
                    }
                >
                    <svg
                        width="16"
                        height="16"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.7"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        aria-hidden="true"
                    >
                        <rect
                            x="8"
                            y="3"
                            width="8"
                            height="4"
                            rx="1"
                        />
                        <path d="M8 5H5v16h14V5h-3" />
                    </svg>

                    {t(
                        'Tampal daripada papan klip',
                        'Paste from clipboard'
                    )}
                </button>

                <button
                    type="button"
                    className="dj-inline-action"
                    disabled={a.busy}
                    onClick={() => T(sample)}
                >
                    {t(
                        'Cuba contoh',
                        'Try an example'
                    )}
                </button>

            </div>

          </>
        ) : mode === 'voice' && voiceInput === 'speak' ? (
          <section className="speech-input" aria-labelledby="speech-heading">
            <div className="speech-mode-switch" role="group" aria-label={t('Kaedah input suara', 'Voice input method')}>
              <button type="button" className="speech-mode-active" onClick={() => { stopListening(true); setVoiceInput('speak'); }}>
                {t('Bercakap terus', 'Speak directly')}
              </button>
              <button type="button" className="secondary" onClick={() => { stopListening(true); setVoiceInput('upload'); }}>
                {t('Muat naik rakaman', 'Upload recording')}
              </button>
            </div>

            <div className="speech-heading-row">
              <div>
                <h3 id="speech-heading">{t('Cakap, kami taipkan', 'Speak and we’ll transcribe')}</h3>
                <p className="muted">{t('Pilih bahasa pertuturan sebelum mula.', 'Choose the spoken language before you start.')}</p>
              </div>
              <label className="speech-language">
                <span>{t('Bahasa', 'Language')}</span>
                <select value={speechLanguage} disabled={listening} onChange={event => setSpeechLanguage(event.target.value)}>
                  <option value="ms-MY">Bahasa Melayu</option>
                  <option value="en-MY">English</option>
                </select>
              </label>
            </div>

            <div className={`speech-recorder ${listening ? 'is-listening' : ''}`}>
              <button
                type="button"
                className={`speech-mic ${listening ? 'is-listening' : ''}`}
                onClick={() => listening ? stopListening() : startListening()}
                aria-label={listening ? t('Hentikan rakaman', 'Stop listening') : t('Mula bercakap', 'Start speaking')}
              >
                {listening ? (
                  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="7" y="7" width="10" height="10" rx="2" /></svg>
                ) : (
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="9" y="2" width="6" height="12" rx="3" /><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8" /></svg>
                )}
              </button>
              <div className="speech-recorder-copy" aria-live="polite">
                <strong>{listening ? t('Sedang mendengar...', 'Listening...') : text ? t('Semak transkrip anda', 'Review your transcript') : t('Tekan mikrofon untuk mula', 'Tap the microphone to begin')}</strong>
                <span>{listening ? t('Bercakap dengan jelas. Tekan butang untuk berhenti.', 'Speak clearly. Select the button when you’re done.') : t('Teks akan muncul di bawah dan boleh disunting.', 'Your words will appear below and can be edited.')}</span>
              </div>
              {listening && <span className="speech-pulse" aria-hidden="true" />}
            </div>

            {speechError && (
              <p className="speech-error" role="alert">
                {speechError === 'unsupported' && t('Pengesanan suara tidak disokong oleh pelayar ini. Anda boleh menaip transkrip atau memuat naik rakaman.', 'Speech recognition is not supported in this browser. You can type a transcript or upload a recording.')}
                {speechError === 'denied' && t('Akses mikrofon ditolak. Benarkan mikrofon dalam tetapan pelayar, atau taip mesej / muat naik rakaman.', 'Microphone access was denied. Allow microphone access in browser settings, or type the message / upload a recording.')}
                {speechError === 'missing-microphone' && t('Mikrofon tidak ditemui. Sambungkan mikrofon atau gunakan pilihan teks dan muat naik.', 'No microphone was found. Connect one, or use text input and upload instead.')}
                {speechError === 'no-speech' && t('Tiada pertuturan dikesan. Cuba lagi di tempat yang lebih senyap.', 'No speech was detected. Try again in a quieter place.')}
                {speechError === 'network' && t('Perkhidmatan pengecaman suara tidak dapat dicapai. Cuba lagi atau muat naik rakaman.', 'The speech recognition service could not be reached. Try again or upload a recording.')}
                {speechError === 'interrupted' && t('Pengecaman suara terganggu. Cuba mulakan semula.', 'Speech recognition was interrupted. Please try again.')}
                {speechError === 'failed' && t('Pengecaman suara gagal dimulakan. Cuba lagi atau gunakan pilihan lain.', 'Speech recognition could not start. Try again or use another option.')}
              </p>
            )}

            <label className="speech-transcript-label">
              <span>{t('Transkrip tawaran kerja', 'Job offer transcript')}</span>
              {interimTranscript && <small aria-live="polite">{t('Sedang ditranskripsikan', 'Transcribing')}</small>}
              <textarea
                className="speech-transcript"
                value={text}
                maxLength={10000}
                onChange={event => T(event.target.value)}
                placeholder={t('Transkrip akan dipaparkan di sini. Anda juga boleh menaip atau membetulkannya.', 'Your transcript will appear here. You can also type or edit it.')}
                aria-label={t('Transkrip boleh disunting', 'Editable transcript')}
              />
              <small className="muted">{text.length.toLocaleString()} / 10,000</small>
            </label>

            <div className="speech-actions">
              <button type="button" className="secondary" disabled={!text && !speechError} onClick={() => { stopListening(); T(''); setSpeechError(null); }}>
                {t('Kosongkan', 'Clear')}
              </button>
              {!listening && <button type="button" className="secondary" onClick={startListening}>{t('Cuba lagi', 'Try again')}</button>}
              <button type="button" className="speech-upload-link" onClick={() => { stopListening(true); setVoiceInput('upload'); }}>
                {t('Atau muat naik rakaman', 'Or upload a recording')}
              </button>
            </div>

            <p className="speech-privacy-note">
              {t('Nota privasi: pengecaman suara dalam pelayar mungkin menghantar audio ke perkhidmatan pengecaman luaran. Semak dan betulkan transkrip sebelum analisis.', 'Privacy: browser speech recognition may send audio to an external recognition service. Review and correct the transcript before analysis.')}
            </p>
            <p className="speech-accuracy-warning" role="note">
              <strong>{t('Semak ketepatan transkrip', 'Check transcription accuracy')}</strong>{' '}
              {t('Pengecaman suara boleh tersilap, terutama untuk nama, jumlah bayaran dan bahasa bercampur. Betulkan teks sebelum analisis. Jika transkrip tidak tepat, muat naik fail audio untuk pilihan transkripsi lain.', 'Speech recognition can make mistakes, especially with names, payment amounts and mixed languages. Correct the text before analysis. If it is inaccurate, upload the audio file for another transcription option.')}
            </p>
          </section>
        ) : (
          <div className="upload-section">
            {mode === 'voice' && (
              <div className="speech-mode-switch" role="group" aria-label={t('Kaedah input suara', 'Voice input method')}>
                <button type="button" className="secondary" onClick={() => setVoiceInput('speak')}>{t('Bercakap terus', 'Speak directly')}</button>
                <button type="button" className="speech-mode-active" onClick={() => setVoiceInput('upload')}>{t('Muat naik rakaman', 'Upload recording')}</button>
              </div>
            )}
            <h3>
              {mode === 'image'
                ? t(
                    'Muat naik tangkapan skrin',
                    'Upload a screenshot'
                  )
                : t(
                    'Muat naik rakaman suara',
                    'Upload a voice recording'
                  )}
            </h3>

            <p className="muted">
              {mode === 'image'
                ? t(
                    'Gunakan tangkapan skrin mesej tawaran kerja anda.',
                    'Use a screenshot of your job offer message.'
                  )
                : t(
                    'Muat naik mesej suara daripada majikan anda.',
                    'Upload a voice message from your employer.'
                  )}
            </p>

            <input
              ref={fileInput}
              type="file"
              hidden
              style={{ display: 'none' }}
              accept={
                  mode === 'image'
                      ? 'image/png,image/jpeg,image/webp'
                      : '.ogg,.mp3,.m4a,.wav'
              }
              onChange={e => {
                selectFile(e.target.files?.[0] || null);
                e.target.value = '';
              }}
            />

            <div
              className={
                `upload-zone ${dragging ? 'dragging' : ''}`
              }
              onDragOver={e => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={e => {
                e.preventDefault();
                setDragging(false);
                selectFile(e.dataTransfer.files[0] || null);
              }}
            >
              <div className="upload-icon">
                {mode === 'image' ? (
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <rect
                      x="3"
                      y="3"
                      width="18"
                      height="18"
                      rx="3"
                    />
                    <circle cx="8.5" cy="8.5" r="1.5" />
                    <path d="m21 15-5-5L5 21" />
                  </svg>
                ) : (
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M3 10v4" />
                    <path d="M7 6v12" />
                    <path d="M12 3v18" />
                    <path d="M17 6v12" />
                    <path d="M21 10v4" />
                  </svg>
                )}
              </div>

              <h3>
                {t(
                  'Seret dan lepaskan fail di sini',
                  'Drag and drop your file here'
                )}
              </h3>

              <p className="muted">
                {t(
                  'atau pilih fail daripada peranti anda',
                  'or browse files on your device'
                )}
              </p>

              <button
                type="button"
                onClick={() => fileInput.current?.click()}
              >
                {file
                  ? t('Tukar fail', 'Replace file')
                  : t('Pilih fail', 'Choose file')}
              </button>

              <small className="muted">
                  {mode === 'image'
                      ? 'PNG, JPG, WEBP'
                      : 'OGG, MP3, M4A, WAV'}
                  {' · '}
                  {mode === 'image'
                      ? t('Maksimum 5 MB', 'Maximum 5 MB')
                      : t('Maksimum 10 MB', 'Maximum 10 MB')}
              </small>              

              {!file && (
                <small className="muted">
                  {t(
                    'Tiada fail dipilih',
                    'No file selected'
                  )}
                </small>
              )}
            </div>

            {fileError && (
              <p className="alert" role="alert">
              {mode === 'image'
                  ? t(
                      'Pilih imej PNG, JPG atau WEBP sehingga 5 MB.',
                      'Select a PNG, JPG or WEBP image up to 5 MB.'
                  )
                  : t(
                      'Pilih audio OGG, MP3, M4A atau WAV sehingga 10 MB.',
                      'Select OGG, MP3, M4A or WAV audio up to 10 MB.'
                  )
              }
                
              </p>
            )}

            {file && (
              <div className="selected-file">
                <div className="selected-file-info">
                  <strong>{file.name}</strong>

                  <small className="muted">
                    {(file.size / (1024 * 1024)).toFixed(2)} MB
                    {' · '}
                    {t('Sedia dihantar', 'Ready to submit')}
                  </small>
                </div>

                <button
                  type="button"
                  className="secondary"
                  onClick={removeFile}
                >
                  {t('Buang', 'Remove')}
                </button>
              </div>
            )}

            {file && preview && mode === 'image' && (
              <div className="upload-preview">
                <img
                  className="preview"
                  src={preview}
                  alt={t(
                    'Tangkapan skrin yang dipilih',
                    'Selected screenshot'
                  )}
                />
              </div>
            )}

            {file && preview && mode === 'voice' && (
              <audio
                className="audio-preview"
                controls
                src={preview}
                aria-label={t(
                  'Pratonton rakaman suara',
                  'Voice recording preview'
                )}
              />
            )}

            {mode === 'voice' && (
              <p className="upload-note">
                {t(
                  'Analisis rakaman suara memerlukan perkhidmatan transkripsi audio.',
                  'Voice recording analysis requires an audio transcription service.'
                )}
              </p>
            )}
          </div>
        )}

        <div className="dj-privacy-note">

            <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
            >
                <rect
                    x="5"
                    y="10"
                    width="14"
                    height="11"
                    rx="2"
                />
                <path d="M8 10V6a4 4 0 0 1 8 0v4" />
            </svg>

            <div>
                <strong>
                    {t(
                        'Jaga maklumat peribadi anda',
                        'Protect your personal information'
                    )}
                </strong>

                <p>
                    {t(
                        'Padam nombor kad pengenalan, kod OTP dan maklumat perbankan sebelum menghantar tawaran.',
                        'Remove IC numbers, OTPs and banking details before submission.'
                    )}
                </p>
            </div>

        </div>

        <button
            type="button"
            className="dj-submit-button"
            disabled={
                a.busy ||
                listening ||
                (usesTextInput
                    ? !text.trim() || text.length > 10000
                    : !file || !!fileError)
            }
            onClick={() =>
                a.run(async () => {
                    if (usesTextInput && !text.trim()) {
                        throw Error(t('Masukkan mesej tawaran kerja.', 'Enter a job message.'));
                    }
                    if (usesTextInput && text.length > 10000) {
                        throw Error(t('Mesej tidak boleh melebihi 10,000 aksara.', 'Message must not exceed 10,000 characters.'));
                    }
                    if (!usesTextInput && (!file || !validFile(file))) {
                        throw Error(
                            mode === 'image'
                                ? t('Pilih imej PNG, JPG atau WEBP sehingga 5 MB.', 'Select a PNG, JPG or WEBP image up to 5 MB.')
                                : t('Pilih audio OGG, MP3, M4A atau WAV sehingga 10 MB.', 'Select OGG, MP3, M4A or WAV audio up to 10 MB.')
                        );
                    }
                    onJob(await api.analyse(text, usesTextInput ? null : file));
                    nav('/jobs/review');
                })
            }
        >
            <span>
                {a.busy
                    ? t('Sedang menganalisis...', 'Analysing your offer...')
                    : t('Semak tawaran saya', 'Review my offer')}
            </span>
            {!a.busy && <span aria-hidden="true">→</span>}
        </button>

        <Feedback a={a} />
      </Card>
    </div>
  );
}

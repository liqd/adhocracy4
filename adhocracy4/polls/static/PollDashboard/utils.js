import django from 'django'

let maxLocalKey = 0

export const getNextLocalKey = () => 'local_' + (maxLocalKey++)

export const QUESTION_TYPES = {
  OPEN: 'open',
  SINGLE: 'single',
  MULTIPLE: 'multiple',
  LIKERT: 'likert'
}

const QUESTION_TYPE_VALUES = Object.values(QUESTION_TYPES)

/** Prefer the canonical API type, fall back to the legacy flags. */
export const getQuestionType = (question) => {
  if (QUESTION_TYPE_VALUES.includes(question?.questionType)) {
    return question.questionType
  }
  if (question?.is_likert) return QUESTION_TYPES.LIKERT
  if (question?.is_open) return QUESTION_TYPES.OPEN
  if (question?.multiple_choice) return QUESTION_TYPES.MULTIPLE
  return QUESTION_TYPES.SINGLE
}

export const getDefaultLikertLabels = () => [
  django.gettext('Strongly disagree'),
  django.gettext('Disagree'),
  django.gettext('Neither agree nor disagree'),
  django.gettext('Agree'),
  django.gettext('Strongly agree')
]

/** Only used in tests to make generated keys deterministic. */
export const resetLocalKeys = () => {
  maxLocalKey = 0
}

export const createEmptyChoice = (isOther = false) => ({
  key: getNextLocalKey(),
  label: isOther ? 'other' : '',
  is_other_choice: isOther,
  is_likert_no_answer: false
})

export const createLikertChoice = (label, isNoAnswer = false) => ({
  key: getNextLocalKey(),
  label,
  is_other_choice: false,
  is_likert_no_answer: isNoAnswer
})

export const createEmptyLikertQuestion = () => ({
  key: getNextLocalKey(),
  label: '',
  help_text: '',
  questionType: QUESTION_TYPES.LIKERT,
  multiple_choice: false,
  is_open: false,
  is_likert: true,
  is_confidential: false,
  choices: getDefaultLikertLabels().map((label) => createLikertChoice(label)),
  image_base64: null,
  image_url: null,
  image_alt_text: ''
})

export const createEmptyQuestion = (isOpen, multipleChoice = false) => ({
  key: getNextLocalKey(),
  label: '',
  help_text: '',
  questionType: isOpen
    ? QUESTION_TYPES.OPEN
    : (multipleChoice ? QUESTION_TYPES.MULTIPLE : QUESTION_TYPES.SINGLE),
  multiple_choice: multipleChoice,
  is_open: isOpen,
  is_likert: false,
  is_confidential: false,
  choices: isOpen ? [] : [createEmptyChoice(), createEmptyChoice()],
  image_base64: null,
  image_url: null,
  image_alt_text: ''
})

/**
 * Questions returned by the poll API are enriched with read-only fields
 * (userChoices, vote counts, ...). Attach stable local keys so the
 * management UI can track items (also unsaved ones) without ids.
 */
export const normalizeQuestion = (question) => ({
  ...question,
  key: question.id != null ? 'q_' + question.id : getNextLocalKey(),
  choices: (question.choices || []).map((choice) => ({
    ...choice,
    key: choice.id != null ? 'c_' + choice.id : getNextLocalKey()
  }))
})

const READ_ONLY_QUESTION_FIELDS = [
  'key',
  'answers',
  'image_url',
  'image_help_text',
  'userChoices',
  'userAnswer',
  'other_choice_answers',
  'other_choice_user_answer',
  'totalVoteCount',
  'totalVoteCountMulti',
  'totalAnswerCount',
  'hasResponses',
  'isReadOnly',
  'authenticated',
  'count'
]

const READ_ONLY_CHOICE_FIELDS = ['key', 'count']

const omit = (object, fields) =>
  Object.keys(object).reduce((result, field) => {
    if (!fields.includes(field)) {
      result[field] = object[field]
    }
    return result
  }, {})

/**
 * Build the questions payload for the poll update API.
 * Read-only fields coming from the API are stripped so the request body
 * only contains what the backend serializer/service understands.
 */
export const buildQuestionsPayload = (questions) =>
  questions.map((question) => {
    const payload = omit(question, READ_ONLY_QUESTION_FIELDS)

    payload.choices = (question.choices || []).map((choice) =>
      omit(choice, READ_ONLY_CHOICE_FIELDS)
    )

    if (question.image_base64 !== undefined) {
      payload.image_base64 = question.image_base64
    }
    payload.image_alt_text = question.image_alt_text || ''
    return payload
  })

export const moveItem = (items, from, to) => {
  if (from === to || from < 0 || to < 0 || from >= items.length || to >= items.length) {
    return items
  }
  const result = [...items]
  const [moved] = result.splice(from, 1)
  result.splice(to, 0, moved)
  return result
}

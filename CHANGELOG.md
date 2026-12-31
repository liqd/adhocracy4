# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
This project (not yet) adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Unreleased

### Added

### Changed

### Fixed

## mB-v2612.2

### Added

- comments_async: add `A4_COMMENTS_COMPACT_LAYOUT` setting to switch between
  the compact comment layout and the legacy pre-#1907 layout. The compact
  layout remains the default.

## mB-v2612.1

### Added

- polls: add a five point Likert scale question type with editable labels,
  an optional "No answer" option, readable results and export summaries.
  The feature is controlled by the new `A4_POLL_ENABLE_LIKERT` setting
  (disabled by default), which gates the editor option and backend creation or
  conversion to Likert questions. Existing Likert questions remain editable.
- captcha: add reusable Cap captcha field, widget and poll component
- comments_async: allow projects to hide the comment and reply placeholders via `A4_COMMENTS_SHOW_PLACEHOLDER`
- moderation: add a moderation dashboard for comments and items with
  read/resolved tabs, filtering, sorting, inline editing and comment deletion

### Changed

- [breaking change] deps: declare react, react-dom, react-leaflet and
  @react-leaflet/core as peer dependencies. Supported pairs are React 18 with
  react-leaflet 4 and React 19 with react-leaflet 5.

### Fixed

- comments_async: render moderator feedback as rich text instead of escaped HTML
- images: let project templates place the Uppy upload trigger themselves, add a fallback preview for dropzones without one, and initialize the default dropzone without an action parent
- moderation: hide deleted comments and only show moderator feedback for
  comments.
- moderation: close the feedback dialog after saving and prevent duplicate
  submissions.
- moderation: list comment replies as separate items and keep moderator
  feedback for a comment in the parent card.
- moderation: update filter counts and tab links when filtering by content
  type, and submit the project overview sorting on change.
- moderation: make "unread" contain all open items and update counts when
  resolving or reopening items.
- moderation: crop long item texts and place the collapse action below the full
  text.

## mB-v2611.2

### Fixed

- deps: pin maplibre to 5.24.0.

## mB-v2611.2

### Added

- polls: new participation flow with start screen, question funnel, progress bar and results view

### Changed

- polls: replace the poll editor with the question list editor from adhocracy-plus
- polls: allow open answers up to 4000 characters
- polls: crop question images to 3:1 at 2100x700 in the Uppy image editor

### Fixed

- polls: resize and compress question images before upload to avoid HTTP 413 errors
- polls: do not offer participation to guests when the project disallows it
- polls: load the Uppy styles on the poll dashboard page

## aplus-v2611.4, aplus-v2611.3, aplus-v2611.2, mB-v2611.1

### Fixed

- maps: gracefully skip map thumbnails for invalid or missing images instead of
  failing the whole page.

## aplus-v2610.1

### Added

- polls: add option to hide preliminary results until phase end
- polls: add mandatory questions that have to be answered before voting
- polls: mark mandatory questions in the poll detail view
- polls: add `HumanReadablePollExportView` which exports one readable column
  per question (selected labels instead of binary choice columns, pipe
  separated multiple choice values, consolidated "other" answers, question
  text as header and respondents ordered by participation with labelled rows)
- emails: add `get_from_email()` hook on `EmailBase` so projects can customize
  the sender address without overriding `dispatch()`.
- exports: add ItemExportWithImageMixin to include images in exports
- exports: export each image on its own row to keep image links clickable
- comments_async: expose the current user's avatar in the comment list response

### Changed

- Dependencies: use pnpm for more secure package management
- dashboard forms: make coerce_bool_choice public so a+ can use for project create guests setting
- comments_async: compact comment section with connected replies

## aplus-v2607.1

### Added
- projects: `allow_guest_users` defaults to `False` ("Only registered users can
  participate"); existing projects are updated on migrate.
- projects: add per-project `allow_guest_users` setting to control guest user
  participation (requires `A4_ENABLE_GUEST_USERS` and django-guest-user).

## meinBerlin-v2606.3

### Added

- Images on polls questions now behind feature flag

### Fixed

- Images on polls questions UI

## meinBerlin-v2606.1

### Added

- CreatorContactExportMixin for Contact information fields for submission of ideas/proposals
- Polls: optional confidential questions
- Polls: Initiators can add images to questions

### Fixed

- Offline events no longer trigger notification on phase start (only 72 hours before event)

## meinBerlin-v2604.1

### Fixed

- Update offline events notifications actions

## aplus-v2603.03, roots-v2604.01

### Fixed

- Allow subcomments-ratings

## aplus-v2602.1

### Fixed

- Delete Local Image after leaving Form

## aplus-v2601.1

### Fixed

- Remove: Images stay in the upload section other Forms Bug

### Added

- Accessibility improvements to comments

## mB-v2512.2

### Fixed

- Images remain in the upload section through validation
- Accessibility improvements regarding alternative texts
- Accessibility improvements regarding semantic structure and adaptability
- Accessibility improvements regarding structured navigation and consistent focus indication
- Accessibility improvements, keyboard navigation of lists and popups, aria labels
- Address Search Input field behaviour


### Changed

- Using uv as python package manager now
- Adding support for django 5.2
- Projects description, frontend limitation of 170 characters

## mB-v2509.1

### Changed

- Update api url for address search (PR #1815)
- Alert Text for Followed projects includes like to notification settings (Task 828)

## aplus-v2508.3

### Fixed

- Fixed Poll Export to be more efficient

## aplus-v2508.1

### Fixed

- Poll deletion bug fixed, added forwardRef to PollDashboard child components

## mB-v2507.1

### Added

- The non registered users are added to the Vote export. Votes and additional answers are included.

### Changed

- requirements: Set Django to 5.1
- pyproject.toml: Upper dependencies to <5.2
- Changed migration Files to not include index_together anymore due to crashing the migrations process
- Django Dependencys to > 3.2 < 5.1 in pyproject.toml

### Fixed

- Added identifier for dashboard project module menu so translation doesn't break conditional display of "Location"

## mB-v2504.2

### Added

- polls alert if not authenticated
- allow users to use scrollbar

### Changed

- comments report and share in the dropdown

### Fixed

- 400 error due to object id missing in comments_async
- redirect/login message for polls

## mB-v2504.1

### Changed

- project admin model to GIS admin model to render the map for point field in django admin dashboard
- projects migration 0049 to address different datatypes the `point` field is saved as or corrupted.
- Refactored static/Modal.jsx
- Replaced Bootstrap modals with native HTML `<dialog>`
- Migrated from Bootstrap classes to custom CSS classes
- Modified `react_reports.py` to adapt data passing pattern for new modal structure
- FollowButton.jsx: Added ability to add custom classes customize with `customClasses` parameter
- FollowButton.jsx: Implemented alert relocation capability with `alertTarget` parameter and
- FollowButton.jsx: Added warning style to unfollowing alerts for better visual feedback- tests: replace the ckeditor fields with TextField in migrations to be able to remove the django-ckeditor package
- **BREAKING CHANGE** Migrate the point field of the `Project` /
`ProjectLocationMixin` to GeoDjango. This requires the usage of a database with
geospatial support (.e.g spatialite, postgresql with postgis)
- use spatialite as database to support GeoDjango

### Fixed

- fixed other answer input field being disabled for unregistered users
- fix Captcha text mode not reacting to input
- GeoJsonPointMixin can accept also dict payload

### Added

- Mobile-specific modal styling with bottom sheet animation
- New CSS classes following `a4-modal` prefix convention
- Input validation and error handling for ReportModal.jsx
- add new `PointSerializerMixin` which enables a serializer to correctly save geojson features as GeoDjango
in the database and serialize it back as geojson feature.
- new action verb `publish`, currently used for published projects

### Removed

- Removed Bootstrap modal dependencies- remove the no longer needed django-ckeditor package, the transition to
django-ckeditor-5 has been done now.


## aplus-v2501.1

### Removed

- removed the deprecated django-ckeditor fields

### Added

- Added PollDetail/TextareaWithCounter.jsx and PollDetail/ChoiceRow.jsx
- `Voting Options` section to PollDashboard/EditPollManagement.jsx
- new setting `A4_EMAIL_ATTACHMENTS` if you need more than the `email_logo.png` attachement in your emails
  - this allows you to add custom attachments to the emails, even those set in a4

### Changed

- Renamed and refactored PollDetail/PollQuestion.jsx into PollDetail/PollChoice.jsx
- Refactored PollDetail/CharCounter.jsx
- refactored static/Alert.jsx

## mb-v2412.1

### Fixed

- prevent a new comment to be posted multiple times when repeatedly clicking
  submit by disabling the button after it's clicked for the first time (#1428)
- fix error alerts not showing correctly when adding/editing comments
- fix console warning / broken code when editing comments (#1491)
- fix child comment success alert shown again after hiding and then showing the
  replies again. (#1532)
- replace removed turf `inside` function with `booleanPointinPolygon`

### Added

- extent the api mock in adhocracy4/static/__mocks__/api.js to include some
  comment endpoints
- add various tests for comments
- add option to allow unregistered users to vote in a poll:
  - the feature is controlled via a new django setting `A4_POLL_ENABLE_UNREGISTERED_USERS` to enable or disable it
- add a new captcha react component to integrate the captcha in the poll
- add a poll_voted signal which is sent when a user has voted on a poll.
- RatingBox takes an optional render function to customize rendering
- added `jest-dom` to tests, allowing for nicer matchers like `toBeInTheDocument`
- added a rating_api file to allow for more modular api calls

### Changed

- Comment model now uses the RateableQuerySet class to get ratings for a comment (#284)
- image upload for projects organised by date
- redesign AI report to be readable
- only show AI report when there's a useful label (catnodecis and catneutral don't
count as labels)
- Modified the input type for text inputs PollOpenQuestion.jsx and PollQuestion.jsx to textarea.
- Changed PollQuestion.jest.jsx
- added a new div to `Alert.jsx` with the class name `a4-alert__content` to keep    semantic structure consistent with mein berlin
- added a new class called `a4-alert__container` to `Alert.jsx`- **Breaking Change** The react_comments_async templatetag no longer returns the
  comment categories as a data attribute. The categories are now included in the
  data returned from the comment api endpoint if called with `categories=true`.
  If the templatetag is called with `with_categories=True` and the react comments
  are used they automatically fetch the categories, so no changes are necessary.
- added new modifier classes to `PollResults.jsx`, `PollOpenQuestion.jsx` and `PollQuestion.jsx` for customized paddings
- replaced `<span></span>` with react fragment to keep consistency- Ratings are now functional components
- RatingBox has been split into RatingBox and RatingButton
- redirect when logged out now goes back to specific comment if the object was a comment
- fixed a bug where the GeoJsonMarker would not update if passing new props for `icon`
- migrate renovate config
- update babel monorepo
- update dependency @maplibre/maplibre-gl-leaflet to v0.0.22
- update dependency @testing-library/jest-dom to v6.6.3
- update dependency @testing-library/react to v16
- update dependency black to v24.10.0
- update dependency bleach to v6.2.0
- update dependency django to v4.2.16
- update dependency django-allauth to v65
- update dependency django-filter to v24.3
- update dependency djangorestframework to v3.15.2
- update dependency easy-thumbnails to v2.10
- update dependency eslint-plugin-promise to v6.4.0
- update dependency esquery to v1.6.0
- update dependency factory-boy to v3.3.1
- update dependency faker to v33.1.0
- update dependency flake8 to v7.1.1
- update dependency husky to v9.1.7
- update dependency lint-staged to v15.2.10
- update dependency psycopg to v3.2.3
- update dependency pytest to v8.3.4
- update dependency pytest-cov to v6
- update dependency pytest-django to v4.9.0
- update dependency rules to v3.5
- update eslint packages
- update dependency @turf/turf to v7.1.0
- update dependency shpjs to v6


## aplus-v2406.3

### Fixed

- add missing get_blueprint_type_display to module model
- comments_async: fix child comments not being editable by creator
- comments_async: hide "Join the discussion" headline when editing
  a comment

### Changed

- make wording for ai report toggle more specific

## aplus-v2406.1

### Added

- react components for generating a leaflet map:
  - A basic map component that renders a polygon, tilelayer and zoom controls
  - MaplibreGL Tilelayer to implement `@maplibre/maplibre-gl-leaflet`
  - MarkerClusterLayer to implement `leaflet.markercluster`
  - MapPopup to provide basic html wrapping
  - AddMarkerControl to allow users to set a marker on a map within a
    constraining polygon
  - GeoJsonMarker to fetch the coords from GeoJson and render a jsx Marker
- added an utility in python to easily get all relevant map settings
- add/move ControlBarDropdown component from meinBerlin to a4
- add/move ControlBarSearch component from meinBerlin to a4. The placeholder
  text is now set via the `placeholder` prop.
- add/move Select compontent from meinBerlin to a4
- Add a new CommentControlBar component which uses ControlBarDropdown and
  ControlBarSearch for sorting and searching comments. There's no support for
  category filtering yet.
- **Breaking Change** Add a new subtitle "Discussion" above comment filters.
- comments_async/comment_form: add a span with class
  a4-comments_char-count-word which can be used to hide the trailing wording for the character count. The word will still be read by screenreaders.
- comments_async/comment_form: the cancel button is now wrapped in a div with class a4-comments__comment-form__actions__left.
- comments_async/comment_form: the action button is now wrapped in a div with class a4-comments__comment-form__actions__right.
- **Breaking Change** Added a heading to the comment_form when commenting is
  allowed. The heading can be controlled with the a4-comments__comment-form__heading-commenting-allowed" css class.

### Changed

- move the old comment search and filter into its own component
  CommentFilters
- **Breaking Change** Use the above mentioned CommentControlBar for sorting and
  filtering by default. You can pass `noControlBar` as props to comment_box to
  keep using the old filters.
- **Breaking Change** comments_async/comment_box: rename class visually-hidden to
  a4-sr-only as we want to move away from using bootstrap classes directly.
- **Breaking Change** comments_async/comment_form: the default height of the
  textarea has been increased from 46 to 75. We might have to add a way to set
  the initial height dynamically in the future.
- **Breaking Change** comments_async/comment_form: remove me-2 class from
  submitButton as we want to move away from using bootstrap classes directly.
  You can apply it to a4-comments__cancel-edit-input instead.
- **Breaking Change** comments_async/comment_form: rename general-form to
  a4-comments__comment-form__form to be more in line with BEM naming.
- **Breaking Change** comments_async/comment_form: wrap form elements in a form-group class according to
  mb styleguide. This might add an unwanted margin-bottom if used with
  Bootstrap.
- **Breaking Change** comments_async/comment_form: removed the placeholder from
  textarea.
- **Breaking Change** comments_async/comment_form: replace col with
  a4-comments__comment-form__actions on the div wrapping the cancel and action button. You
  can use @extend .d-flex, @extend .col-12 and @extend .col-sm-6 to retain
  bootstrap behavior.
- **Breaking Change** comments_async/comment_form: replace col with
  a4-comments__comment-form_terms-of-use on the the div wrapping the terms of
  use checkbox. You can use @extend .col-12 and @extend .col-sm-6 to retain
  bmotstrap behavior.
- update js and python dependencies

### Removed

- **Breaking Change** Removed the "Comments" headline in
  comment_box. This is replaced by the new "Discussion" subtitle above.
- removed peerDependencies from package.json to make updating js packages easier

### Fixed

- categories: make the icon form field optional, fixes category form not
  accepting a category without icon.


## mB-v2402.1

### Added
- add a changelog folder and readme with guideline for new changelog system
- add template tag for image alt text with test (!7481 a+)
- add CategoryAliasFactory and tests static get_category_alias()
- add LabelAliasFactory and tests static get_label_alias()
- tests for ImageMetadataMixin in ProjectBasicForm
- added initial_slide to context of module detail views
- adhocracy4/projects/mixins: extra context for insignts if insight model exists (#2492)
- gitignore: .python-version for pyenv
- retreival of image name to save as new image instance when project is duplicated
- custom migration for iframes to make them work with ckeditor5 (WARNING:
  backing up your database before running is recommended).
- added dependency beautifulsoup4
- added an ImageAltTextValidator to enforce alt text on img tags. The validator
  is used for project information and result.
- Add AiReport component to show the AiReport below user comments and in the
  dashboard
- Add SwitchButton component
- support for celery task queues
- template for github pull requests
- templatetag which disables iframes to stop them from loading if javascript is
  disabled

### Changed
- move CategoryFactory and LabelFactory to /test folder, so they can be used in other projects
- exports/mixins/items: show category and label alias in exports
- use CategoryAlias and LabelAlias in export if present
- apps/modules: change blueprint_type to char field (was creating migrations in forked projects after django upgrade to 4.x)
- apps/categories: change CategoryChoiceField for icons from moded field to simple field
  (was creating migrations in forked projects)
- apps/projects:
  add topics model/table
  make topics a m2m relation to projects
  stop making use of django-multiselectfield as it's not maintained
- apps/projects: topics should be first created and then added to project in migration
- replace django-ckeditor with django-ckeditor-5
- update helptext for project information and result with info about image alt
  text and move them from the model to the form
- reports: the serializer now also return the "username" and "created" fields
- refactor follow to be functional and add aria described by for when no alert shown and use a4 prefix for classes so external style liberies can be used (story !7618/7701)
- redirect to login page when follow button is pressed and user is not logged
  in
- **Breaking Change** Deprecated
  dashboard.mixins.DashboardComponentDeleteSignalMixin,
  for forms / POST requests use
  dashboard.mixins.DashboardComponentFormSignalMixin instead.
  DashboardComponentDeleteSignalMixin will be removed in the next version.
- make django translation mock return the original text
- psycopg to 3.1.12
- Django from 3.2.20 to 4.0
  - added migrations for max_length
- Django-allauth from 0.54.0 to 0.55.0 to be compatible with django 4.2
  unique email is now only a constrain if it is already verified.
  This takes place if ACCOUNT_UNIQUE_EMAIL is enabled in the settings
- Django from 4.0 to 4.1
  Reverse relations need to be saved before being called from the object they relate
- Django from 4.1 to 4.2
  any fields modified in the custom save() methods should be added to the update_fields keyword argument before calling super()
  retrieve referer in requests from headers instead of META

### Fixed
- fixed comment infinite scrolling not working
- fixed anchor links and scrollTo not working when comment was not on the first
  pagination page
- fix comment count not including child comments on module tiles, lists, map
  pins and detail view
- apps/projects: project's topics_name property should iterate through m2m relation
- delete logic moved to form_valid method after django upgrade in dashboard component mixin
- duplicated image path when a project gets duplicated in the dashboard
- follow templatetag is setting the project slug instead of the name
- fix map attribution not being set for vector tile maps if loaded from settings
- fix comment count plurals not updating properly
- fix an error when opening a module which is marked as draft in a multimodule
  project

### Removed
- removed RichTextCollapsibleField
- removed RichtTextCollapsibleMixin
- django-background-tasks from settings and requirements
- requirements: django-multiselectfield.
  Project.topics are now m2m with Topic, as the django-multiselectfield lib has not been supported.
  see the [docs](https://github.com/liqd/adhocracy4/blob/main/docs/topic_enums.md) for more info.

## mB-v2307

### Added

- image alt-text field to project model and form. (!1425)
- image mixin to ensure all images added in projects and related models require meta data in form of alt-text and copyright. (!1425)
- add CategoryAliasFilter and LabelAliasFilter for category and label filters with custom label (#1436)
- add markdown rules to editorconfig

### Changed

- actions: only create actions for phases and projects if the project is not
  a draft (!1437)
- reformat CHANGELOG.md


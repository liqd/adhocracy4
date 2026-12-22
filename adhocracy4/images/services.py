from contextlib import contextmanager
from threading import local

from django.db import transaction
from easy_thumbnails.files import get_thumbnailer

_deferred_deletions = local()


def _delete_images(imagefields):
    for imagefield in imagefields:
        try:
            thumbnailer = get_thumbnailer(imagefield)
            thumbnailer.delete_thumbnails()
            if imagefield.name:
                imagefield.storage.delete(imagefield.name)
        except ValueError:
            pass


def delete_images(imagefields):
    pending = getattr(_deferred_deletions, "pending", None)
    if pending is not None:
        pending.extend(imagefields)
    else:
        _delete_images(imagefields)


@contextmanager
def defer_image_deletion():
    if getattr(_deferred_deletions, "pending", None) is not None:
        yield
        return

    pending = []
    _deferred_deletions.pending = pending
    try:
        yield
    except Exception:
        _deferred_deletions.pending = None
        raise
    else:
        _deferred_deletions.pending = None
        if pending:
            transaction.on_commit(lambda: _delete_images(pending))

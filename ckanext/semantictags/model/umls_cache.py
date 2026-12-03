import datetime
import logging
from sqlalchemy import Column, DateTime, String, Text, func, or_
from sqlalchemy.ext.declarative import declarative_base
import os
from ckan.common import asbool, config

import ckan.model as model

UMLS_ENABLED_KEY = 'umls.enabled'


log = logging.getLogger(__name__)
Base = declarative_base()

class UMLSTagCache(Base):
    __tablename__ = 'semantictags_umls_cache'

    cui = Column(String(32), primary_key=True)
    ckan_tag_name = Column(String(100), nullable=False, index=True)
    preferred_name = Column(Text, nullable=False)
    iri = Column(Text, nullable=False, unique=True)
    definition = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
        nullable=False,
    )

def is_umls_enabled():
    raw = os.environ.get('CKAN__UMLS__ENABLED')
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        raw = config.get('ckan.umls.enabled') or config.get(UMLS_ENABLED_KEY)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return False
    return asbool(raw)


def init_table():
    if model.meta.engine is None:
        log.warning('Skipping semantictags_umls_cache init: SQLAlchemy engine not ready')
        return
    Base.metadata.create_all(bind=model.meta.engine, checkfirst=True)
    log.debug('Initialized semantictags_umls_cache table')

class UMLSCacheQuery:
    @staticmethod
    def get_by_cui(cui):
        return model.Session.query(UMLSTagCache).filter_by(cui=cui).first()

    @staticmethod
    def get_by_iri(iri):
        return model.Session.query(UMLSTagCache).filter_by(iri=iri).first()

    @staticmethod
    def get_by_tag_name(tag_name):
        if not tag_name:
            return None
        normalized = tag_name.strip().lower()
        row = (
            model.Session.query(UMLSTagCache)
            .filter(
                or_(
                    func.lower(UMLSTagCache.ckan_tag_name) == normalized,
                    func.lower(UMLSTagCache.preferred_name) == normalized,
                )
            )
            .first()
        )
        if row or '-' not in normalized:
            return row

        # Fallback for UMLS tags previously saved with munge_tag (spaces -> hyphens)
        return (
            model.Session.query(UMLSTagCache)
            .filter(
                func.replace(func.lower(UMLSTagCache.ckan_tag_name), ' ', '-') == normalized
            )
            .first()
        )

    @staticmethod
    def search(query, limit=10):
        pattern = f'%{(query or "").strip()}%'
        if pattern == '%%':
            return []
        return (
            model.Session.query(UMLSTagCache)
            .filter(
                or_(
                    UMLSTagCache.ckan_tag_name.ilike(pattern),
                    UMLSTagCache.preferred_name.ilike(pattern),
                    UMLSTagCache.cui.ilike(pattern),
                )
            )
            .limit(limit)
            .all()
        )

    @staticmethod
    def upsert(cui, ckan_tag_name, preferred_name, iri, definition=None):
        row = UMLSCacheQuery.get_by_cui(cui) or UMLSCacheQuery.get_by_iri(iri)
        if row:
            row.ckan_tag_name = ckan_tag_name
            row.preferred_name = preferred_name
            row.iri = iri
            if definition is not None:
                row.definition = definition
            row.updated_at = datetime.datetime.utcnow()
        else:
            row = UMLSTagCache(
                cui=cui,
                ckan_tag_name=ckan_tag_name,
                preferred_name=preferred_name,
                iri=iri,
                definition=definition,
            )
            model.Session.add(row)
        model.Session.commit()
        return row
    

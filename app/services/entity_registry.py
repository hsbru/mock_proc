from app.services.engagement import EngagementService

# Central registry of all domain entities.
# Each entry carries the label shown in the UI, the list of user-visible fields,
# and a UI-metadata dict (step_name → list of UI dicts) for entities that have
# a service driving their task screens.
ENTITY_REGISTRY: dict[str, dict] = {
    'SleepStudy': {
        'label': 'Sleep Study',
        'fields': ['state'],
        'uis': {},
    },
    'Engagement': {
        'label': 'Engagement',
        'fields': ['state', 'note'],
        'uis': EngagementService.get_ui_meta_dict(),
    },
}

"""Comfy Router image model: what the owner may choose and what is refused before sending.

Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
"""
from opendirector.domain.projects import ProjectError

PROTOCOL = 'comfy_router'
BASE = 'https://api.comfy.org'
FLUX_IMAGE_MODEL = 'bfl/flux-2-pro'
IMAGE_PROFILE = 'comfy-router-image'
PROMPT_LIMIT = 20000
IMAGE_OUTPUTS = (('16:9', '1920x1088'), ('16:9', '1280x720'), ('9:16', '1088x1920'), ('9:16', '720x1280'),
                 ('1:1', '1024x1024'), ('3:2', '1536x1024'), ('2:3', '1024x1536'))


def validate_model(config):
    # The key and the prompt go to Comfy's own address and nowhere else.
    if (config.get('kind') != 'image' or config.get('modelId') != FLUX_IMAGE_MODEL
            or str(config.get('url') or '').rstrip('/') != BASE
            or config.get('connectionType', 'api') != 'api' or config.get('authMode', 'bearer') != 'bearer'):
        raise ProjectError('Comfy 线上图片需使用官方地址 https://api.comfy.org、API 密钥和模型 bfl/flux-2-pro。',
                           422, code='comfy_router_model')


def validate_prompt(prompt):
    if not prompt.strip() or len(prompt) > PROMPT_LIMIT:
        raise ProjectError('Comfy 图片提示词不能为空，且最多 20,000 字符。', 422, code='comfy_router_prompt')

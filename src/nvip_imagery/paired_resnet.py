"""Shared ResNet18 encoder and temporally symmetric land-cover decoder for aligned RGB dates."""
import torch
from torch import nn
from torch.nn import functional as F
from torchvision.models import resnet18, resnet34


def conv_block(inputs, outputs):
    return nn.Sequential(nn.Conv2d(inputs, outputs, 3, padding=1, bias=False),
                         nn.BatchNorm2d(outputs), nn.ReLU(inplace=True))


class PairedResNet(nn.Module):
    def __init__(self, *, flair=False):
        super().__init__()
        self.encoder = resnet34(weights=None) if flair else resnet18(weights=None)
        del self.encoder.layer4, self.encoder.fc, self.encoder.avgpool
        self.deep = conv_block(256, 32)
        self.middle = nn.Conv2d(128, 32, 1)
        self.shallow = nn.Conv2d(64, 32, 1)
        self.merge = conv_block(32, 32)
        self.head = nn.Sequential(conv_block(64, 32), nn.Conv2d(32, 3, 1))
        mean = [105.08 / 255, 110.87 / 255, 101.82 / 255] if flair else [0.485, 0.456, 0.406]
        std = [52.17 / 255, 45.38 / 255, 44.00 / 255] if flair else [0.229, 0.224, 0.225]
        self.register_buffer("mean", torch.tensor(mean).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(std).view(1, 3, 1, 1))

    def forward(self, images):
        # Pack both dates into a single encoder call, then exchange temporal context.
        rgb = torch.cat(images.unbind(1), dim=0)
        rgb = ((rgb - self.mean) / self.std).contiguous(memory_format=torch.channels_last)
        enc = self.encoder
        stem = enc.relu(enc.bn1(enc.conv1(rgb)))
        early = enc.layer1(enc.maxpool(stem))
        mid = enc.layer2(early)
        deep = self.deep(enc.layer3(mid))
        features = self.middle(mid) + F.interpolate(deep, size=mid.shape[-2:], mode="bilinear", align_corners=False)
        features = self.merge(self.shallow(early) + F.interpolate(
            features, size=early.shape[-2:], mode="bilinear", align_corners=False))
        first, second = features.chunk(2)
        delta = torch.cat((first - second, second - first))
        logits = self.head(torch.cat((features, delta), dim=1))
        logits = F.interpolate(logits, size=images.shape[-2:], mode="bilinear", align_corners=False)
        return torch.stack(logits.chunk(2), dim=1)

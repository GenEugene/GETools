# GETOOLS is under the terms of the MIT License
# Copyright (c) 2018-2024 Eugene Gataulin (GenEugene). All Rights Reserved.

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

# Author: Eugene Gataulin tek942@gmail.com https://www.linkedin.com/in/geneugene https://discord.gg/heMxJhTqCz
# Source code: https://github.com/GenEugene/GETools or https://app.gumroad.com/geneugene

import maya.cmds as cmds
import maya.mel as mel


# Collision type constants
COLLISION_HARD = "hard"
COLLISION_SOFT = "soft"

# Default collision settings for HARD mode
_hardCollisionSettings = {
	"thickness": 0.1,
	"bounce": 0.0,
	"friction": 0.5,
	"stickiness": 0.0,
	"trappedCheck": True,
	"pushOut": 1.0,
	"pushOutRadius": 0.5,
	"collideStrength": 1.0,
}

# Default collision settings for SOFT mode
_softCollisionSettings = {
	"thickness": 0.02,
	"bounce": 0.2,
	"friction": 0.1,
	"stickiness": 0.0,
	"trappedCheck": False,
	"pushOut": 0.0,
	"pushOutRadius": 0.0,
	"collideStrength": 1.0,
}


def CreateNRigidCollider(meshObject, nucleus, name="collider", collisionType=COLLISION_HARD, parentGroup=None):
	"""Create an nRigid passive collider from a mesh object and connect it to a nucleus solver.

	Args:
		meshObject: The polygon mesh to use as a collision surface.
		nucleus: The nucleus solver node to connect the collider to.
		name: Base name for the collider nodes.
		collisionType: COLLISION_HARD or COLLISION_SOFT.
		parentGroup: Optional parent group for organization.

	Returns:
		Tuple of (nRigidTransform, nRigidShape) or None if creation failed.
	"""
	if not cmds.objExists(meshObject):
		cmds.warning("Collision object '{0}' does not exist".format(meshObject))
		return None

	if not cmds.objExists(nucleus):
		cmds.warning("Nucleus node '{0}' does not exist".format(nucleus))
		return None

	# Verify the object has a mesh shape
	shapes = cmds.listRelatives(meshObject, shapes=True, type="mesh")
	if not shapes:
		cmds.warning("Object '{0}' has no mesh shape, cannot create collider".format(meshObject))
		return None

	meshShape = shapes[0]

	# Create nRigid node
	nRigidTransform = cmds.createNode("transform", name=name + "_nRigid", skipSelect=True)
	nRigidShape = cmds.createNode("nRigid", name=name + "_nRigidShape", parent=nRigidTransform, skipSelect=True)

	# Connect time
	cmds.connectAttr("time1.outTime", nRigidShape + ".currentTime")

	# Connect mesh to nRigid
	cmds.connectAttr(meshShape + ".worldMesh[0]", nRigidShape + ".inputMesh")

	# Find the next available input index on the nucleus for passive objects
	passiveIndex = _GetNextAvailableIndex(nucleus, "inputPassive")

	# Connect nRigid to nucleus
	cmds.connectAttr(nRigidShape + ".currentState", nucleus + ".inputPassive[{0}]".format(passiveIndex))
	cmds.connectAttr(nRigidShape + ".startState", nucleus + ".inputPassiveStart[{0}]".format(passiveIndex))
	cmds.connectAttr(nucleus + ".startFrame", nRigidShape + ".startFrame")

	# Apply collision settings based on type
	settings = _hardCollisionSettings if collisionType == COLLISION_HARD else _softCollisionSettings
	_ApplyCollisionSettings(nRigidShape, settings, collisionType)

	# Parent to group if specified
	if parentGroup and cmds.objExists(parentGroup):
		cmds.parent(nRigidTransform, parentGroup)

	cmds.select(clear=True)
	return (nRigidTransform, nRigidShape)


def _GetNextAvailableIndex(nucleus, attributeName):
	"""Find the next available multi-attribute index on a nucleus node."""
	index = 0
	while True:
		connections = cmds.listConnections(
			"{0}.{1}[{2}]".format(nucleus, attributeName, index),
			source=True, destination=False
		)
		if not connections:
			return index
		index += 1


def _ApplyCollisionSettings(nRigidShape, settings, collisionType):
	"""Apply collision settings to an nRigid shape node.

	For HARD collisions, we configure the nRigid for maximum repulsion:
	- High thickness to create a collision shell
	- Zero bounce to prevent energy injection
	- Trapped check enabled to detect and resolve penetrations
	- Push out enabled to forcibly eject penetrating particles
	"""
	cmds.setAttr(nRigidShape + ".thickness", settings["thickness"])
	cmds.setAttr(nRigidShape + ".bounce", settings["bounce"])
	cmds.setAttr(nRigidShape + ".friction", settings["friction"])
	cmds.setAttr(nRigidShape + ".stickiness", settings["stickiness"])
	cmds.setAttr(nRigidShape + ".trappedCheck", settings["trappedCheck"])
	cmds.setAttr(nRigidShape + ".pushOut", settings["pushOut"])
	cmds.setAttr(nRigidShape + ".pushOutRadius", settings["pushOutRadius"])
	cmds.setAttr(nRigidShape + ".collideStrength", settings["collideStrength"])

	# HARD collision specific: enable isDynamic=False for true passive collider
	cmds.setAttr(nRigidShape + ".isDynamic", False)

	if collisionType == COLLISION_HARD:
		# For HARD collisions, maximize collision detection reliability
		# Set collision layer and higher solver substeps via the collider
		cmds.setAttr(nRigidShape + ".collisionLayer", 0)


def ConfigureNucleusForHardCollision(nucleus):
	"""Configure a nucleus solver for reliable hard collision detection.

	Increases substeps and collision iterations to prevent tunneling and
	ensure that fast-moving particles cannot skip through collision surfaces.

	Args:
		nucleus: The nucleus solver node name.
	"""
	if not cmds.objExists(nucleus):
		return

	# Increase substeps to prevent tunneling (particles passing through thin surfaces)
	cmds.setAttr(nucleus + ".subSteps", 10)

	# Increase max collision iterations for more accurate collision resolution
	cmds.setAttr(nucleus + ".maxCollisionIterations", 20)

	# Enable collision layer range for better collision handling
	cmds.setAttr(nucleus + ".usePlane", False)

	# Set space scale for appropriate collision detection
	cmds.setAttr(nucleus + ".spaceScale", 1.0)


def ConfigureNucleusForSoftCollision(nucleus):
	"""Configure a nucleus solver for soft collision (standard settings).

	Uses default substeps which is sufficient for soft collision response
	where some penetration is acceptable.

	Args:
		nucleus: The nucleus solver node name.
	"""
	if not cmds.objExists(nucleus):
		return

	cmds.setAttr(nucleus + ".subSteps", 3)
	cmds.setAttr(nucleus + ".maxCollisionIterations", 4)


def ConfigureParticleForHardCollision(particleShape):
	"""Configure an nParticle for hard collision response.

	Sets particle collision attributes to ensure robust collision with zero penetration.
	This works together with the nucleus and nRigid settings for full hard collision.

	Args:
		particleShape: The nParticle shape node name.
	"""
	if not cmds.objExists(particleShape):
		return

	# Enable collision on the particle
	cmds.setAttr(particleShape + ".collide", True)

	# Set collision width offset - creates a safety margin around the particle
	cmds.setAttr(particleShape + ".collideWidthScale", 2.0)

	# Self-collision is not needed for single-particle overlapper
	cmds.setAttr(particleShape + ".selfCollide", False)

	# Set solver display to show collision radius for debugging
	cmds.setAttr(particleShape + ".solverDisplay", 1)


def ConfigureParticleForSoftCollision(particleShape):
	"""Configure an nParticle for soft collision response.

	Standard collision settings that allow some penetration flexibility.

	Args:
		particleShape: The nParticle shape node name.
	"""
	if not cmds.objExists(particleShape):
		return

	cmds.setAttr(particleShape + ".collide", True)
	cmds.setAttr(particleShape + ".collideWidthScale", 1.0)
	cmds.setAttr(particleShape + ".selfCollide", False)


def RemoveCollider(nRigidTransform):
	"""Remove a collider node and clean up connections.

	Args:
		nRigidTransform: The transform node of the nRigid collider.
	"""
	if cmds.objExists(nRigidTransform):
		cmds.delete(nRigidTransform)


def GetMeshFromSelection():
	"""Get polygon mesh objects from the current selection.

	Returns:
		List of mesh transform names, or empty list.
	"""
	selected = cmds.ls(selection=True, long=True)
	meshObjects = []
	for obj in selected:
		shapes = cmds.listRelatives(obj, shapes=True, type="mesh")
		if shapes:
			meshObjects.append(obj)
	return meshObjects
